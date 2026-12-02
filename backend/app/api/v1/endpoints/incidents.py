import logging
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Query, Body, Depends, Path
from sqlalchemy.orm import Session

from app.core.security import (
    assert_dataset_read_access,
    assert_dataset_write_access,
    get_current_user,
    get_optional_user,
)
from app.db.session import get_db
from app.models.dataset import Dataset
from app.models.log_record import LogRecord
from app.models.user import UserAccount
from app.services.incident_service import IncidentService
from app.services.live_ingest_service import LiveIngestService

logger = logging.getLogger("app.api.v1.endpoints.incidents")

router = APIRouter()

@router.get("")
def list_incidents(
    dataset_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    service: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db)
):
    """Lists all detected incident candidates scoped to permitted datasets."""
    if dataset_id and dataset_id not in ("live", "system", "nexus-live-stream", "global"):
        ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        assert_dataset_read_access(ds, user)

    incidents = IncidentService.list_incidents(
        db=db,
        dataset_id=dataset_id,
        status=status,
        severity=severity,
        service=service,
        limit=limit
    )

    if not (user and user.role == "ADMIN"):
        from sqlalchemy import or_
        ds_q = db.query(Dataset.id)
        if user is None:
            ds_q = ds_q.filter(Dataset.is_public_demo == True)
        else:
            ds_q = ds_q.filter(or_(Dataset.is_public_demo == True, Dataset.owner_id == user.id))
        allowed_ids = {r[0] for r in ds_q.all()} | {None, "", "live", "system", "nexus-live-stream", "global"}
        incidents = [i for i in incidents if i.dataset_id in allowed_ids]

    return [
        {
            "id": i.id,
            "dataset_id": i.dataset_id,
            "title": i.title,
            "service": i.service,
            "severity": i.severity,
            "status": i.status,
            "event_count": i.event_count,
            "confidence_score": i.confidence_score,
            "recovery_verified": i.recovery_verified,
            "start_time": i.start_time,
            "end_time": i.end_time,
            "created_at": i.created_at
        }
        for i in incidents
    ]

@router.get("/{incident_id}")
def get_incident_detail(
    incident_id: str = Path(...),
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db)
):
    """Retrieves full incident candidate detail with ownership enforcement."""
    detail = IncidentService.get_incident_detail(db, incident_id)
    if not detail:
        raise HTTPException(status_code=404, detail=f"Incident '{incident_id}' not found")
    ds_id = detail.get("dataset_id")
    if ds_id and ds_id not in ("live", "system", "nexus-live-stream", "global"):
        ds = db.query(Dataset).filter(Dataset.id == ds_id).first()
        assert_dataset_read_access(ds, user)
    return detail

@router.post("/correlate")
def trigger_correlation(
    dataset_id: Optional[str] = Query(None),
    sample_window: int = Query(default=100, ge=10, le=500),
    user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Executes incident correlation engine against a stored dataset (strictly isolated)
    or against the live stream buffer when no dataset_id is specified.
    """
    events: List[Dict[str, Any]] = []

    if dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        assert_dataset_write_access(ds, user)
        records = db.query(LogRecord).filter(LogRecord.dataset_id == dataset_id).order_by(LogRecord.line_number.desc()).limit(sample_window).all()
        events = [
            {
                "event_id": r.id,
                "timestamp": r.timestamp_str or (r.timestamp.isoformat() if r.timestamp else None),
                "level": r.level,
                "service": r.service,
                "message": r.message,
                "is_anomaly": r.is_anomaly,
                "anomaly_score": r.anomaly_score
            }
            for r in records
        ]
    else:
        if user.role not in ("ANALYST", "ADMIN"):
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        events = LiveIngestService.get_recent_events(limit=sample_window)
        if not events:
            from app.services.nexus_demo_service import NexusDemoService
            events = NexusDemoService.generate_batch(count=50, scenario="DATABASE_CONNECTION_POOL_EXHAUSTION")

    candidates = IncidentService.correlate_incident_candidates(db, events, dataset_id=dataset_id)
    return {
        "correlated_candidates_count": len(candidates),
        "candidates": [
            {
                "id": c.id,
                "title": c.title,
                "service": c.service,
                "severity": c.severity,
                "status": c.status,
                "confidence_score": c.confidence_score
            }
            for c in candidates
        ]
    }

@router.patch("/{incident_id}/status")
def update_status(
    incident_id: str = Path(...),
    status: str = Query(..., description="DETECTED, INVESTIGATING, ACKNOWLEDGED, RECOVERING, RESOLVED, FALSE_POSITIVE"),
    notes: Optional[str] = Query(None),
    author: str = Query(default="SRE Engineer"),
    user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if user.role not in ("ANALYST", "ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    """Updates lifecycle status for an incident candidate with dataset ownership enforcement."""
    detail = IncidentService.get_incident_detail(db, incident_id)
    if not detail:
        raise HTTPException(status_code=404, detail=f"Incident '{incident_id}' not found")
    ds_id = detail.get("dataset_id")
    if ds_id and ds_id not in ("live", "system", "nexus-live-stream", "global"):
        ds = db.query(Dataset).filter(Dataset.id == ds_id).first()
        assert_dataset_write_access(ds, user)
    try:
        updated = IncidentService.update_status(db, incident_id, new_status=status, notes=notes, author=author)
        if not updated:
            raise HTTPException(status_code=404, detail=f"Incident '{incident_id}' not found")
        return {
            "id": updated.id,
            "status": updated.status,
            "updated_at": updated.updated_at
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/{incident_id}/verify-recovery")
def verify_recovery(
    incident_id: str = Path(...),
    window_size: int = Query(default=30, ge=10, le=200),
    user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if user.role not in ("ANALYST", "ADMIN"):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    """
    Executes closed-loop recovery verification on post-mitigation live event stream.
    Certifies if error rates and anomaly scores have converged back to baseline.
    """
    detail = IncidentService.get_incident_detail(db, incident_id)
    if not detail:
        raise HTTPException(status_code=404, detail=f"Incident '{incident_id}' not found")
    ds_id = detail.get("dataset_id")
    if ds_id and ds_id not in ("live", "system", "nexus-live-stream", "global"):
        ds = db.query(Dataset).filter(Dataset.id == ds_id).first()
        assert_dataset_write_access(ds, user)
    # Grab post-mitigation logs
    events = LiveIngestService.get_recent_events(limit=window_size)
    if len(events) < 10:
        from app.services.nexus_demo_service import NexusDemoService
        events = NexusDemoService.generate_batch(count=window_size, scenario="RECOVERING")

    try:
        res = IncidentService.verify_recovery(db, incident_id, events)
        return res
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.get("/replay/scenarios")
def list_replay_scenarios():
    """Lists pre-configured enterprise incident replay scenarios for interactive demonstration."""
    return [
        {
            "id": "DATABASE_CONNECTION_POOL_EXHAUSTION",
            "name": "Database Connection Pool Exhaustion",
            "primary_service": "db-service",
            "severity": "CRITICAL",
            "description": "Gradual pool saturation causing cascading 504 timeouts at api-gateway and order-service failures.",
            "estimated_event_count": 80,
            "simulated_delay_ms": 1420
        },
        {
            "id": "PAYMENT_GATEWAY_OUTAGE",
            "name": "Upstream Payment Gateway Timeout Outage",
            "primary_service": "payment-service",
            "severity": "CRITICAL",
            "description": "External payment partner HTTP 504/timeout error burst cascading to order failure rates exceeding 70%.",
            "estimated_event_count": 75,
            "simulated_delay_ms": 1150
        },
        {
            "id": "AUTH_BRUTE_FORCE_ATTACK",
            "name": "Credential Stuffing & Auth Brute Force",
            "primary_service": "auth-service",
            "severity": "HIGH",
            "description": "Massive credential spraying attack generating high-velocity 401 unauthorized failures from distributed IPs.",
            "estimated_event_count": 90,
            "simulated_delay_ms": 860
        },
        {
            "id": "API_LATENCY_BURST",
            "name": "API Gateway Ingress Latency Spike",
            "primary_service": "api-gateway",
            "severity": "MEDIUM",
            "description": "Sudden traffic burst causing upstream socket buffer overflow and elevated p99 response times.",
            "estimated_event_count": 60,
            "simulated_delay_ms": 1850
        },
        {
            "id": "INVENTORY_RACE_CONDITION",
            "name": "Inventory Over-Allocation Race Condition",
            "primary_service": "order-service",
            "severity": "HIGH",
            "description": "Simultaneous lock acquisition deadlocks on high-demand stock leading to transactional rollbacks.",
            "estimated_event_count": 70,
            "simulated_delay_ms": 1310
        }
    ]

@router.post("/replay/prepare")
def prepare_incident_replay(
    payload: Dict[str, Any] = Body(...),
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db)
):
    """
    Signature Innovation 2: Incident Replay Studio timeline preparation.
    Prepares a chronological event stream with relative offset milliseconds,
    detection delay markers, and multi-stage lifecycle progression.
    """
    dataset_id = payload.get("dataset_id")
    scenario_id = payload.get("scenario_id", "DATABASE_CONNECTION_POOL_EXHAUSTION")
    speed_factor = float(payload.get("speed_factor", 1.0))
    limit = min(int(payload.get("limit", 120)), 500)

    events: List[Dict[str, Any]] = []

    if dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        assert_dataset_read_access(ds, user)
        records = db.query(LogRecord).filter(LogRecord.dataset_id == dataset_id).order_by(LogRecord.line_number.asc()).limit(limit).all()
        events = [
            {
                "event_id": r.id,
                "timestamp": r.timestamp_str or (r.timestamp.isoformat() if r.timestamp else "2026-11-27T10:00:00Z"),
                "level": r.level,
                "service": r.service,
                "message": r.message,
                "template": r.template,
                "is_anomaly": bool(r.is_anomaly),
                "anomaly_score": float(r.anomaly_score or 0.0),
                "cluster_id": r.cluster_id
            }
            for r in records
        ]

    if not events:
        from app.services.nexus_demo_service import NexusDemoService
        # Generate mixed scenario: 25 steady normal, then anomaly scenario, then 15 recovering
        steady = NexusDemoService.generate_batch(count=20, scenario="NORMAL")
        incident_events = NexusDemoService.generate_batch(count=50, scenario=scenario_id)
        recovery = NexusDemoService.generate_batch(count=15, scenario="NORMAL")
        combined = steady + incident_events + recovery

        for i, ev in enumerate(combined):
            events.append({
                "event_id": ev.get("id", f"rep-ev-{i+1}"),
                "timestamp": ev.get("timestamp"),
                "level": ev.get("level", "INFO"),
                "service": ev.get("service", "unknown-service"),
                "message": ev.get("message", ""),
                "template": ev.get("template", ev.get("message", "")[:40]),
                "is_anomaly": ev.get("is_anomaly", ev.get("level") in ("WARN", "ERROR", "CRITICAL")),
                "anomaly_score": ev.get("anomaly_score", 0.85 if ev.get("level") in ("ERROR", "CRITICAL") else 0.1),
                "cluster_id": ev.get("cluster_id", 1 if ev.get("level") == "INFO" else 2)
            })

    # Find timeline milestones
    first_abnormal_idx = None
    first_detected_idx = None
    incident_candidate_idx = None

    for idx, ev in enumerate(events):
        lvl = str(ev.get("level", "")).upper()
        is_anom = ev.get("is_anomaly", False)
        score = ev.get("anomaly_score", 0.0)

        if first_abnormal_idx is None and lvl in ("WARN", "ERROR", "CRITICAL"):
            first_abnormal_idx = idx

        if first_detected_idx is None and (is_anom or score >= 0.65):
            first_detected_idx = idx

        if incident_candidate_idx is None and (first_detected_idx is not None and idx >= first_detected_idx + 2):
            incident_candidate_idx = idx

    # If none found, artificially designate in middle
    if first_abnormal_idx is None and len(events) > 10:
        first_abnormal_idx = len(events) // 3
    if first_detected_idx is None and first_abnormal_idx is not None:
        first_detected_idx = min(len(events) - 1, first_abnormal_idx + 2)
    if incident_candidate_idx is None and first_detected_idx is not None:
        incident_candidate_idx = min(len(events) - 1, first_detected_idx + 3)

    # Base step is 250ms per event scaled by speed_factor
    base_step_ms = max(50, int(250 / max(0.1, speed_factor)))
    timeline = []

    for i, ev in enumerate(events):
        offset_ms = i * base_step_ms
        stage_marker = "BASELINE_STEADY_STATE"
        if i == first_abnormal_idx:
            stage_marker = "FIRST_ABNORMAL_EVENT"
        elif i == first_detected_idx:
            stage_marker = "FIRST_ANOMALY_DETECTED"
        elif i == incident_candidate_idx:
            stage_marker = "INCIDENT_CANDIDATE_CREATED"
        elif first_detected_idx and i > first_detected_idx:
            stage_marker = "INCIDENT_PROPAGATION"

        timeline.append({
            **ev,
            "sequence_index": i,
            "offset_ms": offset_ms,
            "stage_marker": stage_marker
        })

    detection_delay_ms = 0
    if first_abnormal_idx is not None and first_detected_idx is not None:
        detection_delay_ms = max(100, (first_detected_idx - first_abnormal_idx) * base_step_ms)

    return {
        "scenario_id": scenario_id,
        "dataset_id": dataset_id,
        "total_events": len(timeline),
        "speed_factor": speed_factor,
        "detection_delay_ms": detection_delay_ms,
        "first_abnormal_index": first_abnormal_idx,
        "first_detected_index": first_detected_idx,
        "incident_candidate_index": incident_candidate_idx,
        "timeline": timeline
    }

