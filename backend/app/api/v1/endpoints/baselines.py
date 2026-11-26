import logging
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Query, Body, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.log_record import LogRecord
from app.services.behavior_service import BehaviorService
from app.services.live_ingest_service import LiveIngestService

logger = logging.getLogger("app.api.v1.endpoints.baselines")

router = APIRouter()

@router.get("/current")
def get_current_baseline(dataset_id: Optional[str] = Query(None)):
    """Returns the current established behavioral baseline and its statistical profile."""
    model = BehaviorService.get_or_create_baseline(dataset_id=dataset_id)
    return model.to_dict()

@router.post("/calibrate")
def calibrate_baseline(
    dataset_id: Optional[str] = Query(None),
    use_live_buffer: bool = Query(default=True),
    db: Session = Depends(get_db)
):
    """
    Calibrates a new versioned behavior baseline.
    Can draw samples from the live in-memory event buffer or from a saved dataset.
    """
    events: List[Dict[str, Any]] = []

    if use_live_buffer:
        events = LiveIngestService.get_recent_events(limit=1000)

    if not events and dataset_id:
        records = db.query(LogRecord).filter(LogRecord.dataset_id == dataset_id).limit(1000).all()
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

    if not events:
        # Fallback to generating baseline from NEXUS normal traffic
        from app.services.nexus_demo_service import NexusDemoService
        events = NexusDemoService.generate_batch(count=150, scenario="NORMAL")

    result = BehaviorService.calibrate_baseline(events, dataset_id=dataset_id)
    return result

@router.get("/classify")
def classify_system_behavior(
    dataset_id: Optional[str] = Query(None),
    sample_window: int = Query(default=50, ge=5, le=500),
    db: Session = Depends(get_db)
):
    """
    Evaluates recent log stream behavior against baseline and classifies operational state:
    NORMAL, ELEVATED_ERROR, EMERGING_UNUSUAL_PATTERN, ABNORMAL_SERVICE, INCIDENT_CANDIDATE, RECOVERING, or INSUFFICIENT_EVIDENCE.
    """
    events: List[Dict[str, Any]] = []

    # 1. First check live stream buffer
    live_events = LiveIngestService.get_recent_events(limit=sample_window)
    if len(live_events) >= 10:
        events = live_events
    elif dataset_id:
        records = db.query(LogRecord).filter(LogRecord.dataset_id == dataset_id).order_by(LogRecord.line_number.desc()).limit(sample_window).all()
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

    classification = BehaviorService.classify_behavior(events)
    return classification

@router.get("/unknown-patterns")
def discover_unknown_patterns(
    limit: int = Query(default=10, ge=1, le=50)
):
    """Discovers recurring unknown/novel log templates absent from the established baseline."""
    events = LiveIngestService.get_recent_events(limit=500)
    if not events:
        from app.services.nexus_demo_service import NexusDemoService
        events = NexusDemoService.generate_batch(count=100)

    patterns = BehaviorService.discover_unknown_patterns(events, limit=limit)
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

    result = BehaviorService.analyze_unknown_log(raw_log=raw_log, dataset_id=dataset_id, service=service)
    return result

