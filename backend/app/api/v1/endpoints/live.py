import json
import asyncio
import logging
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Body
from fastapi.responses import StreamingResponse

from app.core.security import require_roles
from app.models.user import UserAccount
from app.services.live_ingest_service import LiveIngestService
from app.services.nexus_demo_service import NexusDemoService

logger = logging.getLogger("app.api.v1.endpoints.live")

router = APIRouter()

@router.get("/stats")
def get_live_stats():
    """Returns real-time ingestion velocity, error proportions, and active buffer stats."""
    return LiveIngestService.get_stats()

@router.get("/buffer")
def get_buffer(limit: int = Query(default=100, ge=1, le=1000)):
    """Returns recent events from the in-memory circular buffer."""
    return {
        "count": len(LiveIngestService.get_recent_events(limit)),
        "events": LiveIngestService.get_recent_events(limit)
    }

@router.post("/events")
def ingest_event(
    payload: Dict[str, Any] = Body(...),
    dataset_id: Optional[str] = Query(None),
    _user: UserAccount = Depends(require_roles("ANALYST", "ADMIN")),
):
    """Ingests a single structured log event into the live stream."""
    return LiveIngestService.ingest_live_event(payload, dataset_id=dataset_id)

@router.post("/batch")
def ingest_batch(
    payload: List[Dict[str, Any]] = Body(...),
    dataset_id: Optional[str] = Query(None),
    _user: UserAccount = Depends(require_roles("ANALYST", "ADMIN")),
):
    """Ingests a batch of structured log events into the live stream."""
    count = LiveIngestService.ingest_batch(payload, dataset_id=dataset_id)
    return {"ingested_count": count, "status": "SUCCESS"}

@router.post("/buffer/clear")
def clear_buffer(_user: UserAccount = Depends(require_roles("ANALYST", "ADMIN"))):
    """Clears the live event circular buffer."""
    cleared = LiveIngestService.clear_buffer()
    return {"cleared_events": cleared, "status": "CLEARED"}

@router.post("/pause")
def set_pause(
    paused: bool = Query(...),
    _user: UserAccount = Depends(require_roles("ANALYST", "ADMIN")),
):
    """Pauses or resumes live ingestion into buffer."""
    res = LiveIngestService.set_paused(paused)
    return {"is_paused": res}

@router.get("/stream")
async def stream_live_events(request: Request, history: int = Query(default=30, ge=0, le=200)):
    """
    Server-Sent Events (SSE) streaming endpoint.
    Streams new log events in real-time to connected clients, preceded by optional recent history.
    """
    queue = LiveIngestService.register_subscriber()

    async def event_generator():
        try:
            # 1. Send recent history if requested
            if history > 0:
                recent = LiveIngestService.get_recent_events(limit=history)
                for ev in recent:
                    yield f"data: {json.dumps(ev)}\n\n"

            # 2. Continuous real-time stream
            while True:
                if await request.is_disconnected():
                    break

                try:
                    # Wait for next event with a 2-second timeout to send keep-alive comment
                    data = await asyncio.wait_for(queue.get(), timeout=2.0)
                    yield f"data: {data}\n\n"
                except asyncio.TimeoutError:
                    # Send keep-alive SSE ping to prevent proxy/browser timeout
                    yield ": ping\n\n"
                except asyncio.CancelledError:
                    break
        finally:
            LiveIngestService.unregister_subscriber(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )

# --- NEXUS Enterprise Simulator Endpoints ---

@router.get("/nexus/status")
def get_nexus_status():
    """Returns the operational status of the NEXUS virtual microservices generator."""
    return NexusDemoService.get_status()

@router.post("/nexus/start")
def start_nexus(
    rate_per_sec: float = Query(default=5.0, ge=0.5, le=50.0),
    scenario: Optional[str] = Query(None),
    _user: UserAccount = Depends(require_roles("ANALYST", "ADMIN")),
):
    """Starts the NEXUS enterprise microservices traffic generator in the background."""
    return NexusDemoService.start_traffic_generator(rate_per_sec=rate_per_sec, scenario=scenario)

@router.post("/nexus/rate")
def set_nexus_rate(
    rate_per_sec: float = Query(..., ge=0.5, le=50.0),
    _user: UserAccount = Depends(require_roles("ANALYST", "ADMIN")),
):
    """Dynamically updates the event rate (events/sec) of the NEXUS simulator."""
    return NexusDemoService.set_rate(rate_per_sec)

@router.post("/nexus/stop")
def stop_nexus(_user: UserAccount = Depends(require_roles("ANALYST", "ADMIN"))):
    """Stops the NEXUS enterprise traffic generator."""
    return NexusDemoService.stop_traffic_generator()

@router.get("/nexus/scenarios")
def get_nexus_scenarios():
    """Returns the official shared scenario registry for fault injection."""
    return NexusDemoService.get_scenarios()

@router.post("/nexus/scenario")
def set_nexus_scenario(
    scenario: str = Query(..., description="Scenario to inject: NORMAL, DATABASE_CONNECTION_POOL_EXHAUSTION, PAYMENT_GATEWAY_OUTAGE, AUTH_BRUTE_FORCE_ATTACK, INVENTORY_RACE_CONDITION, API_LATENCY_BURST, RECOVERING"),
    duration_sec: float = Query(default=45.0, ge=5.0, le=300.0),
    _user: UserAccount = Depends(require_roles("ANALYST", "ADMIN")),
):
    """Injects a failure scenario into the live NEXUS stream for testing anomaly detection and recovery."""
    try:
        return NexusDemoService.set_scenario(scenario, duration_sec=duration_sec)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
