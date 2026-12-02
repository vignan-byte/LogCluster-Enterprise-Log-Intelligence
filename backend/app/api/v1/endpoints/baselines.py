import logging
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Query, Body, Depends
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
from app.services.behavior_service import BehaviorService
from app.services.live_ingest_service import LiveIngestService

logger = logging.getLogger("app.api.v1.endpoints.baselines")

router = APIRouter()

@router.get("/current")
def get_current_baseline(
    dataset_id: Optional[str] = Query(None),
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Returns the current established behavioral baseline and its statistical profile."""
    if dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        assert_dataset_read_access(ds, user)
    model = BehaviorService.get_or_create_baseline(dataset_id=dataset_id)
    res = model.to_dict()
    res["dataset_id"] = dataset_id
    return res

@router.post("/calibrate")
def calibrate_baseline(
    dataset_id: Optional[str] = Query(None),
    use_live_buffer: bool = Query(default=True),
    user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Calibrates a new versioned behavior baseline.
    When dataset_id is explicitly provided, draws exclusively from that dataset's logs
    to prevent live-buffer or cross-dataset contamination.
    """
    events: List[Dict[str, Any]] = []

    if dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        assert_dataset_write_access(ds, user)
        records = db.query(LogRecord).filter(LogRecord.dataset_id == dataset_id).limit(1000).all()
        if not records:
            raise HTTPException(status_code=400, detail="Cannot calibrate baseline: dataset contains no log records.")
        events = [
            {
                "level": r.level,
                "service": r.service,
                "message": r.message,
                "template": r.template,
                "anomaly_score": r.anomaly_score
            }
            for r in records
        ]
    else:
        if use_live_buffer:
            events = LiveIngestService.get_recent_events(limit=1000)
        if not events:
            from app.services.nexus_demo_service import NexusDemoService
            events = NexusDemoService.generate_batch(count=150, scenario="NORMAL")

    result = BehaviorService.calibrate_baseline(events, dataset_id=dataset_id)
    result["dataset_id"] = dataset_id
    return result

@router.get("/classify")
def classify_system_behavior(
    dataset_id: Optional[str] = Query(None),
    sample_window: int = Query(default=50, ge=5, le=500),
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db)
):
    """
    Evaluates recent log stream or dataset window against its strictly isolated baseline.
    """
    events: List[Dict[str, Any]] = []

    if dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        assert_dataset_read_access(ds, user)
        records = (
            db.query(LogRecord)
            .filter(LogRecord.dataset_id == dataset_id)
            .order_by(LogRecord.line_number.desc())
            .limit(sample_window)
            .all()
        )
        events = [
            {
                "level": r.level,
                "service": r.service,
                "message": r.message,
                "template": r.template,
                "anomaly_score": r.anomaly_score
            }
            for r in records
        ]
    else:
        events = LiveIngestService.get_recent_events(limit=sample_window)

    classification = BehaviorService.classify_behavior(events, dataset_id=dataset_id)
    return classification

@router.get("/unknown-patterns")
def discover_unknown_patterns(
    dataset_id: Optional[str] = Query(None),
    limit: int = Query(default=10, ge=1, le=50),
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Discovers recurring unknown/novel log templates absent from the established baseline."""
    if dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        assert_dataset_read_access(ds, user)
        records = (
            db.query(LogRecord)
            .filter(LogRecord.dataset_id == dataset_id)
            .order_by(LogRecord.line_number.desc())
            .limit(500)
            .all()
        )
        events = [
            {"level": r.level, "service": r.service, "message": r.message, "template": r.template}
            for r in records
        ]
    else:
        events = LiveIngestService.get_recent_events(limit=500)
        if not events:
            from app.services.nexus_demo_service import NexusDemoService
            events = NexusDemoService.generate_batch(count=100)

    patterns = BehaviorService.discover_unknown_patterns(events, dataset_id=dataset_id, limit=limit)
    return {
        "count": len(patterns),
        "patterns": patterns
    }

class UnknownPatternAnalysisRequest:
    pass

@router.post("/unknown-patterns/analyze")
def analyze_unknown_log_pattern(
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db)
):
    """
    Signature Innovation 1: Unknown Log Pattern Taxonomy & Character 3-Gram Distance Analyzer.
    Categorizes arbitrary log messages into the 6-category operational taxonomy:
    KNOWN_NORMAL_PATTERN, KNOWN_UNUSUAL_PATTERN, PREVIOUSLY_UNSEEN_PATTERN,
    BENIGN_RARE_EVENT, POTENTIAL_INCIDENT, or INSUFFICIENT_EVIDENCE.
    """
    raw_log = payload.get("raw_log", "")
    dataset_id = payload.get("dataset_id")
    service = payload.get("service")
    if dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if not ds:
            raise HTTPException(status_code=404, detail="Dataset not found")

    result = BehaviorService.analyze_unknown_log(raw_log=raw_log, dataset_id=dataset_id, service=service)
    return result

