import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.nexus_demo_service import NexusDemoService, SERVICES
from app.services.live_ingest_service import LiveIngestService
from auth_helper import authenticate_client

client = TestClient(app)
authenticate_client(client)

def test_nexus_event_generation_normal():
    """Verify normal NEXUS events conform to schema with microservice tags and latencies."""
    event = NexusDemoService.generate_single_event(forced_scenario="NORMAL")
    assert "timestamp" in event
    assert "event_id" in event
    assert "request_id" in event
    assert event["service"] in SERVICES
    assert event["level"] in ("INFO", "WARN", "ERROR")
    assert isinstance(event["duration_ms"], (int, float))
    assert event["outcome"] in ("SUCCESS", "FAILED")
    assert len(event["message"]) > 5


def test_nexus_scenario_switching():
    """Verify failure scenarios generate characteristic signatures and services."""
    # 1. DB Pool Exhaustion
    db_events = [NexusDemoService.generate_single_event(forced_scenario="DATABASE_CONNECTION_POOL_EXHAUSTION") for _ in range(20)]
    db_failures = [e for e in db_events if "pool" in e["message"].lower() or "504" in e["message"] or e["level"] in ("CRITICAL", "ERROR")]
    assert len(db_failures) > 0, "DB pool scenario must generate database or timeout failures"

    # 2. Payment Gateway Outage
    payment_events = [NexusDemoService.generate_single_event(forced_scenario="PAYMENT_GATEWAY_OUTAGE") for _ in range(20)]
    payment_failures = [e for e in payment_events if "payment" in e["service"] or "checkout" in e["message"].lower() or "502" in e["message"]]
    assert len(payment_failures) > 0, "Payment outage scenario must generate payment or checkout failures"

    # 3. Auth Brute Force
    auth_events = [NexusDemoService.generate_single_event(forced_scenario="AUTH_BRUTE_FORCE_ATTACK") for _ in range(20)]
    auth_failures = [e for e in auth_events if "auth" in e["service"] or "429" in e["message"] or "login" in e["message"].lower()]
    assert len(auth_failures) > 0, "Auth brute force scenario must generate auth warnings or rate limits"


def test_live_ingest_buffer_and_telemetry():
    """Verify in-memory circular buffer, telemetry stats, and buffer clearing."""
    LiveIngestService.clear_buffer()
    
    events = [
        {"message": "User login success", "service": "auth-service", "level": "INFO"},
        {"message": "Order created", "service": "order-service", "level": "INFO"},
        {"message": "Database timeout", "service": "db-service", "level": "ERROR"}
    ]
    LiveIngestService.ingest_batch(events)

    stats = LiveIngestService.get_stats()
    assert stats["buffer_size"] == 3
    assert stats["error_count"] >= 1
    assert stats["level_distribution"].get("INFO") == 2
    assert stats["level_distribution"].get("ERROR") == 1

    recent = LiveIngestService.get_recent_events(limit=2)
    assert len(recent) == 2

    cleared = LiveIngestService.clear_buffer()
    assert cleared == 3
    assert len(LiveIngestService.get_recent_events()) == 0


def test_live_api_endpoints():
    """Verify live API endpoints for stats, buffer, ingestion, and NEXUS control."""
    # 1. Ingest event via POST
    post_res = client.post("/api/v1/live/events", json={
        "message": "API Test Event",
        "service": "api-gateway",
        "level": "INFO"
    })
    assert post_res.status_code == 200
    assert post_res.json()["service"] == "api-gateway"

    # 2. Get stats
    stats_res = client.get("/api/v1/live/stats")
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert "buffer_size" in stats
    assert "events_per_sec" in stats

    # 3. NEXUS Status & Scenario Injection
    status_res = client.get("/api/v1/live/nexus/status")
    assert status_res.status_code == 200
    assert "running" in status_res.json()

    scenario_res = client.post("/api/v1/live/nexus/scenario?scenario=DATABASE_CONNECTION_POOL_EXHAUSTION&duration_sec=10")
    assert scenario_res.status_code == 200
    assert scenario_res.json()["current_scenario"] == "DATABASE_CONNECTION_POOL_EXHAUSTION"

    # Clean up
    NexusDemoService.stop_traffic_generator()
    LiveIngestService.clear_buffer()
