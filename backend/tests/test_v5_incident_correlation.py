import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.db.session import SessionLocal
from app.services.nexus_demo_service import NexusDemoService
from app.services.incident_service import IncidentService
from app.services.troubleshooting_service import TroubleshootingService
from app.models.versioned_results import IncidentCandidate
from auth_helper import authenticate_client

client = TestClient(app)
authenticate_client(client)

def test_incident_correlation_and_explainability():
    """Verify anomaly correlation, root-cause attribution, and 'Why This Incident?' evidence."""
    db = SessionLocal()
    try:
        # Generate DB pool outage cascade
        failure_events = NexusDemoService.generate_batch(count=30, scenario="DATABASE_CONNECTION_POOL_EXHAUSTION")
        candidates = IncidentService.correlate_incident_candidates(db, failure_events)

        assert len(candidates) >= 1
        assert any("pool" in c.root_cause_hypothesis.lower() or "database" in c.root_cause_hypothesis.lower() for c in candidates)
        top_cand = candidates[0]
        assert top_cand.service in ("db-service", "order-service", "api-gateway")
        assert top_cand.severity in ("HIGH", "CRITICAL")
        assert top_cand.confidence_score >= 0.50

        # Detailed view
        detail = IncidentService.get_incident_detail(db, top_cand.id)
        assert detail is not None
        assert "representative_logs" in detail["evidence"]
        assert len(detail["evidence"]["representative_logs"]) > 0
        assert "distinguishing_terms" in detail["evidence"]
        assert "steps" in detail["troubleshooting"]
        assert len(detail["troubleshooting"]["steps"]) >= 2
    finally:
        db.close()


def test_troubleshooting_knowledge_base():
    """Verify deterministic SRE runbook mapping across distinct failure signatures."""
    # 1. DB pool
    guide_db = TroubleshootingService.get_troubleshooting_guide("Failed to acquire connection from pool: active=100/100", "db-service")
    assert guide_db["kb_id"] == "KB-DB-001"
    assert "pg_stat_activity" in guide_db["steps"][0]["command"]

    # 2. Payment outage
    guide_pay = TroubleshootingService.get_troubleshooting_guide("Payment intent pi_123 failed: connection reset by peer", "payment-service")
    assert guide_pay["kb_id"] == "KB-PAY-002"

    # 3. Auth brute force
    guide_auth = TroubleshootingService.get_troubleshooting_guide("Multiple failed logins for user_123; 429 rate limit", "auth-service")
    assert guide_auth["kb_id"] == "KB-AUTH-003"


def test_incident_lifecycle_status_transition():
    """Verify lifecycle state transitions and audit investigation note recording."""
    db = SessionLocal()
    try:
        failure_events = NexusDemoService.generate_batch(count=20, scenario="PAYMENT_GATEWAY_OUTAGE")
        candidates = IncidentService.correlate_incident_candidates(db, failure_events)
        assert len(candidates) > 0
        cand_id = candidates[0].id

        # 1. Transition to INVESTIGATING
        updated = IncidentService.update_status(db, cand_id, "INVESTIGATING", notes="Assigned to on-call payment SRE")
        assert updated.status == "INVESTIGATING"

        # 2. Transition to ACKNOWLEDGED
        updated2 = IncidentService.update_status(db, cand_id, "ACKNOWLEDGED")
        assert updated2.status == "ACKNOWLEDGED"

        # 3. Transition to RESOLVED
        resolved = IncidentService.update_status(db, cand_id, "RESOLVED", notes="Circuit breaker reset; primary gateway restored")
        assert resolved.status == "RESOLVED"
        assert resolved.end_time is not None
    finally:
        db.close()


def test_closed_loop_recovery_verification():
    """Verify automated statistical verification of system recovery against baseline."""
    db = SessionLocal()
    try:
        failure_events = NexusDemoService.generate_batch(count=25, scenario="DATABASE_CONNECTION_POOL_EXHAUSTION")
        candidates = IncidentService.correlate_incident_candidates(db, failure_events)
        assert len(candidates) > 0
        cand_id = candidates[0].id

        # 1. Verification with still-failing traffic should FAIL
        still_failing = NexusDemoService.generate_batch(count=20, scenario="DATABASE_CONNECTION_POOL_EXHAUSTION")
        fail_verif = IncidentService.verify_recovery(db, cand_id, still_failing)
        assert fail_verif["recovery_verified"] is False

        # 2. Verification with healthy post-mitigation traffic should SUCCEED
        healthy_logs = NexusDemoService.generate_batch(count=30, scenario="RECOVERING")
        pass_verif = IncidentService.verify_recovery(db, cand_id, healthy_logs)
        assert pass_verif["recovery_verified"] is True
        assert pass_verif["status"] == "RECOVERING"

        # Check DB state
        cand_db = db.query(IncidentCandidate).filter(IncidentCandidate.id == cand_id).first()
        assert cand_db.recovery_verified is True
        assert cand_db.status == "RECOVERING"
    finally:
        db.close()


def test_incidents_api_endpoints():
    """Verify REST API endpoints for incident candidate correlation, listing, and lifecycle."""
    # 1. Trigger correlation via API
    correlate_res = client.post("/api/v1/incidents/correlate")
    assert correlate_res.status_code == 200
    corr_data = correlate_res.json()
    assert "correlated_candidates_count" in corr_data

    # 2. List incidents
    list_res = client.get("/api/v1/incidents?limit=10")
    assert list_res.status_code == 200
    incidents = list_res.json()
    assert len(incidents) > 0
    test_id = incidents[0]["id"]

    # 3. Detail
    detail_res = client.get(f"/api/v1/incidents/{test_id}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert "evidence" in detail
    assert "troubleshooting" in detail

    # 4. Status update
    patch_res = client.patch(f"/api/v1/incidents/{test_id}/status?status=INVESTIGATING&notes=Automated+Test")
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "INVESTIGATING"

    # 5. Verify recovery
    verif_res = client.post(f"/api/v1/incidents/{test_id}/verify-recovery?window_size=25")
    assert verif_res.status_code == 200
    assert "recovery_verified" in verif_res.json()
