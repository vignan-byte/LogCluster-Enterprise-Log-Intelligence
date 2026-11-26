import json
import uuid
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional
from collections import defaultdict
from sqlalchemy.orm import Session

from app.models.versioned_results import IncidentCandidate, InvestigationNote
from app.models.log_record import LogRecord
from app.services.explanation_service import ExplanationService
from app.services.troubleshooting_service import TroubleshootingService
from app.services.behavior_service import BehaviorService

logger = logging.getLogger("app.services.incident_service")

class IncidentService:
    """
    Enterprise Incident Intelligence & Correlation Engine.
    Correlates anomalous log events across time proximity and microservice topologies,
    computes explainability evidence, provides structured SRE troubleshooting steps,
    and manages the incident candidate lifecycle.
    """

    @classmethod
    def correlate_incident_candidates(
        cls,
        db: Session,
        events: List[Dict[str, Any]],
        dataset_id: Optional[str] = None
    ) -> List[IncidentCandidate]:
        """
        Correlates a stream or batch of events into actionable Incident Candidates.
        Groups related failures by service cascades, error bursts, and request traces.
        """
        if not events:
            return []

        # Filter to anomalous or error events
        anomalous_events = [
            e for e in events
            if str(e.get("level", "INFO")).upper() in ("ERROR", "CRITICAL")
            or e.get("is_anomaly") is True
            or (e.get("anomaly_score") and float(e["anomaly_score"]) >= 0.5)
        ]

        if not anomalous_events:
            return []

        # Group events by correlated cluster:
        # If events share request_id, or if they occur in related services within a 60-second window
        clusters: List[List[Dict[str, Any]]] = []
        visited = set()

        # 1. Group by request_id if present
        request_map = defaultdict(list)
        for i, ev in enumerate(anomalous_events):
            rid = ev.get("request_id")
            if rid:
                request_map[rid].append(i)

        for rid, indices in request_map.items():
            if len(indices) >= 2:
                group = [anomalous_events[idx] for idx in indices]
                clusters.append(group)
                visited.update(indices)

        # 2. Group remaining by service and time proximity
        service_map = defaultdict(list)
        for i, ev in enumerate(anomalous_events):
            if i not in visited:
                svc = ev.get("service") or "unknown"
                service_map[svc].append(ev)

        for svc, svc_events in service_map.items():
            if len(svc_events) >= 2 or any(str(e.get("level")).upper() == "CRITICAL" for e in svc_events):
                clusters.append(svc_events)

        if not clusters:
            # Fallback: Treat all anomalies as a unified incident group if >= 3 events
            if len(anomalous_events) >= 3:
                clusters.append(anomalous_events)
            else:
                return []

        from app.models.dataset import Dataset
        target_dataset_id = dataset_id or "nexus-live-stream"
        ds = db.query(Dataset).filter(Dataset.id == target_dataset_id).first()
        if not ds:
            ds = Dataset(
                id=target_dataset_id,
                name="NEXUS Live Stream",
                original_filename="live.log",
                file_path="live://stream",
                file_size_bytes=0,
                total_lines=0,
                parsed_count=0,
                status="READY"
            )
            db.add(ds)
            db.commit()

        baseline = BehaviorService.get_or_create_baseline(dataset_id=target_dataset_id)
        created_candidates = []

        for group in clusters:
            if not group:
                continue

            # Run Explainability Engine
            explanation = ExplanationService.explain_incident(
                events=group,
                baseline_error_rate=baseline.normal_error_rate
            )

            root_svc = explanation["root_cause_service"]
            hypothesis = explanation["root_cause_hypothesis"]
            rep_logs = explanation["representative_logs"]

            # Run Troubleshooting Engine
            first_msg = rep_logs[0] if rep_logs else ""
            troubleshooting = TroubleshootingService.get_troubleshooting_guide(first_msg, root_svc)

            # Determine severity
            levels = [str(e.get("level", "INFO")).upper() for e in group]
            if "CRITICAL" in levels:
                severity = "CRITICAL"
            elif levels.count("ERROR") >= 3 or explanation["baseline_deviation_pct"] > 500:
                severity = "HIGH"
            else:
                severity = "MEDIUM"

            title = f"{troubleshooting['title']} ({root_svc})"
            candidate_id = str(uuid.uuid4())

            candidate = IncidentCandidate(
                id=candidate_id,
                dataset_id=target_dataset_id,
                title=title,
                service=root_svc,
                severity=severity,
                status="DETECTED",
                event_count=len(group),
                event_ids=json.dumps([e.get("event_id", "") for e in group if e.get("event_id")]),
                trigger_reason=hypothesis,
                root_cause_hypothesis=hypothesis,
                confidence_score=explanation["evidence_strength"],
                start_time=datetime.utcnow(),
                affected_services_json=json.dumps(explanation["affected_services"]),
                evidence_json=json.dumps(explanation),
                troubleshooting_steps_json=json.dumps(troubleshooting),
                recovery_verified=False
            )

            db.add(candidate)
            created_candidates.append(candidate)

        db.commit()
        logger.info(f"Correlated and created {len(created_candidates)} Incident Candidates.")
        return created_candidates

    @classmethod
    def list_incidents(
        cls,
        db: Session,
        dataset_id: Optional[str] = None,
        status: Optional[str] = None,
        severity: Optional[str] = None,
        service: Optional[str] = None,
        limit: int = 50
    ) -> List[IncidentCandidate]:
        """Queries incident candidates with optional filtering."""
        query = db.query(IncidentCandidate)
        if dataset_id:
            query = query.filter(IncidentCandidate.dataset_id == dataset_id)
        if status:
            query = query.filter(IncidentCandidate.status == status.upper())
        if severity:
            query = query.filter(IncidentCandidate.severity == severity.upper())
        if service:
            query = query.filter(IncidentCandidate.service == service)

        return query.order_by(IncidentCandidate.created_at.desc()).limit(limit).all()

    @classmethod
    def get_incident_detail(cls, db: Session, incident_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves full incident detail with parsed JSON explainability and troubleshooting payload."""
        c = db.query(IncidentCandidate).filter(IncidentCandidate.id == incident_id).first()
        if not c:
            return None

        evidence = {}
        if c.evidence_json:
            try:
                evidence = json.loads(c.evidence_json)
            except Exception:
                evidence = {}

        troubleshooting = {}
        if c.troubleshooting_steps_json:
            try:
                troubleshooting = json.loads(c.troubleshooting_steps_json)
            except Exception:
                troubleshooting = {}

        recovery_metrics = {}
        if c.recovery_metrics_json:
            try:
                recovery_metrics = json.loads(c.recovery_metrics_json)
            except Exception:
                recovery_metrics = {}

        affected = []
        if c.affected_services_json:
            try:
                affected = json.loads(c.affected_services_json)
            except Exception:
                affected = [c.service]

        return {
            "id": c.id,
            "dataset_id": c.dataset_id,
            "title": c.title,
            "service": c.service,
            "severity": c.severity,
            "status": c.status,
            "event_count": c.event_count,
            "trigger_reason": c.trigger_reason,
            "root_cause_hypothesis": c.root_cause_hypothesis,
            "confidence_score": c.confidence_score,
            "start_time": c.start_time,
            "end_time": c.end_time,
            "recovery_verified": c.recovery_verified,
            "affected_services": affected,
            "evidence": evidence,
            "troubleshooting": troubleshooting,
            "recovery_metrics": recovery_metrics,
            "created_at": c.created_at,
            "updated_at": c.updated_at
        }

    @classmethod
    def update_status(
        cls,
        db: Session,
        incident_id: str,
        new_status: str,
        notes: Optional[str] = None,
        author: str = "SRE Engineer"
    ) -> Optional[IncidentCandidate]:
        """Updates lifecycle state and optionally appends an audit investigation note."""
        valid_statuses = ["DETECTED", "INVESTIGATING", "ACKNOWLEDGED", "RECOVERING", "RESOLVED", "FALSE_POSITIVE"]
        st = new_status.upper()
        if st not in valid_statuses:
            raise ValueError(f"Invalid status '{new_status}'. Valid transitions: {valid_statuses}")

        c = db.query(IncidentCandidate).filter(IncidentCandidate.id == incident_id).first()
        if not c:
            return None

        c.status = st
        c.updated_at = datetime.utcnow()
        if st == "RESOLVED":
            c.end_time = datetime.utcnow()

        if notes:
            note = InvestigationNote(
                id=str(uuid.uuid4()),
                dataset_id=c.dataset_id or "system",
                title=f"Status changed to {st}",
                notes=notes,
                review_status=st,
                author=author
            )
            db.add(note)

        db.commit()
        db.refresh(c)
        logger.info(f"Incident {incident_id} status updated to {st}")
        return c

    @classmethod
    def verify_recovery(
        cls,
        db: Session,
        incident_id: str,
        post_mitigation_events: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Closed-loop recovery verification engine.
        Evaluates post-mitigation event window against the established baseline to certify recovery.
        """
        c = db.query(IncidentCandidate).filter(IncidentCandidate.id == incident_id).first()
        if not c:
            raise ValueError(f"Incident {incident_id} not found")

        n = len(post_mitigation_events)
        if n < 10:
            return {
                "recovery_verified": False,
                "reason": f"Insufficient post-mitigation events ({n} < 10) to statistically certify recovery.",
                "post_error_rate": 0.0
            }

        baseline = BehaviorService.get_or_create_baseline(dataset_id=c.dataset_id)
        errors = sum(1 for e in post_mitigation_events if str(e.get("level", "INFO")).upper() in ("ERROR", "CRITICAL"))
        post_err_rate = round(errors / max(1, n), 4)

        # Check target service errors specifically
        svc_errors = sum(
            1 for e in post_mitigation_events
            if e.get("service") == c.service and str(e.get("level", "INFO")).upper() in ("ERROR", "CRITICAL")
        )

        is_recovered = (post_err_rate <= baseline.normal_error_rate * 2.0) and (svc_errors <= 1)

        metrics = {
            "pre_incident_baseline_error_rate": baseline.normal_error_rate,
            "post_mitigation_error_rate": post_err_rate,
            "post_mitigation_sample_count": n,
            "target_service_error_count": svc_errors,
            "evaluation_timestamp": datetime.utcnow().isoformat() + "Z"
        }

        if is_recovered:
            c.recovery_verified = True
            c.status = "RECOVERING"
            c.recovery_metrics_json = json.dumps(metrics)
            c.updated_at = datetime.utcnow()
            db.commit()
            logger.info(f"Incident {incident_id} recovery certified: error rate {post_err_rate*100:.1f}%.")
            return {
                "recovery_verified": True,
                "status": "RECOVERING",
                "summary": f"Post-mitigation traffic certified healthy: error rate dropped to {post_err_rate*100:.1f}% (baseline: {baseline.normal_error_rate*100:.1f}%).",
                "metrics": metrics
            }
        else:
            return {
                "recovery_verified": False,
                "status": c.status,
                "summary": f"Recovery verification failed: post-mitigation error rate ({post_err_rate*100:.1f}%) still exceeds baseline.",
                "metrics": metrics
            }
