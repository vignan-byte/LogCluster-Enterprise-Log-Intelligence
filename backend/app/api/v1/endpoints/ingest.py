"""
External Application Ingestion Interface
Phase 10 Compliance: Allows external Python, Node.js, Go, Java, or bash applications
to push structured operational logs into LogCluster over HTTP REST.
"""
import uuid
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends
from app.core.security import verify_ingest_auth
from app.services.live_ingest_service import LiveIngestService
from app.ml.preprocessing.parser import normalize_severity, extract_service, parse_iso_or_common_date

router = APIRouter()


class ExternalLogEvent(BaseModel):
    message: str = Field(..., description="Raw or formatted log message string")
    service: Optional[str] = Field(None, description="Emitting microservice or component")
    level: Optional[str] = Field("INFO", description="Severity level (DEBUG, INFO, WARN, ERROR, CRITICAL)")
    timestamp: Optional[str] = Field(None, description="ISO8601 or epoch timestamp (defaults to current UTC time)")
    source: Optional[str] = Field("external-api", description="Originating host or application name")
    request_id: Optional[str] = Field(None, description="Trace or correlation request identifier")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Arbitrary key-value metadata")


class BatchIngestRequest(BaseModel):
    events: List[ExternalLogEvent] = Field(..., max_length=500, description="Batch of up to 500 log events")


def _process_event(ev: ExternalLogEvent) -> Dict[str, Any]:
    # Determine timestamp
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    ts_str = ev.timestamp or now_iso
    dt, _ = parse_iso_or_common_date(ts_str)
    if not dt:
        ts_str = now_iso

    # Determine severity
    lvl = normalize_severity(ev.level)

    # Determine service
    svc = ev.service
    if not svc or svc.lower() in ["app", "service", "unknown"]:
        extracted = extract_service(ev.message, ev.metadata)
        svc = extracted if extracted != "Unknown Service" else (ev.service or "external-app")

    req_id = ev.request_id or ev.metadata.get("request_id") or f"ext-{uuid.uuid4().hex[:10]}"

    record = {
        "event_id": str(uuid.uuid4()),
        "timestamp": ts_str,
        "service": svc,
        "level": lvl,
        "source": ev.source or "external-api",
        "message": ev.message,
        "request_id": req_id,
        "metadata": ev.metadata or {}
    }
    LiveIngestService.push_raw_event(record)
    return record


@router.post("/logs")
def ingest_single_log(event: ExternalLogEvent, _auth: Dict[str, Any] = Depends(verify_ingest_auth)):
    """Ingests a single structured log event into the real-time stream (requires valid X-API-Key or Bearer auth)."""
    rec = _process_event(event)
    return {
        "status": "ACCEPTED",
        "event_id": rec["event_id"],
        "service": rec["service"],
        "level": rec["level"],
        "timestamp": rec["timestamp"]
    }


@router.post("/logs/batch")
def ingest_batch_logs(batch: BatchIngestRequest, _auth: Dict[str, Any] = Depends(verify_ingest_auth)):
    """Ingests an array of up to 500 log events into the real-time stream (requires valid X-API-Key or Bearer auth)."""
    ingested = []
    for ev in batch.events:
        rec = _process_event(ev)
        ingested.append(rec["event_id"])
    return {
        "status": "ACCEPTED",
        "count": len(ingested),
        "event_ids": ingested
    }
