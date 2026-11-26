import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_unknown_pattern_analyzer():
    response = client.post(
        "/api/v1/baselines/unknown-patterns/analyze",
        json={"raw_log": "2026-11-27 10:00:00 [ERROR] payment-service: Remote connection reset by peer during TLS handshake"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "taxonomy_category" in data
    assert "oov_ratio" in data
    assert "template_distance" in data
    assert "explanation" in data
    assert data["taxonomy_category"] in (
        "KNOWN_NORMAL_PATTERN",
        "KNOWN_UNUSUAL_PATTERN",
        "PREVIOUSLY_UNSEEN_PATTERN",
        "BENIGN_RARE_EVENT",
        "POTENTIAL_INCIDENT",
        "INSUFFICIENT_EVIDENCE"
    )

def test_replay_scenarios_and_prepare():
    scenarios_resp = client.get("/api/v1/incidents/replay/scenarios")
    assert scenarios_resp.status_code == 200
    scenarios = scenarios_resp.json()
    assert len(scenarios) >= 5
    assert any(s["id"] == "DATABASE_CONNECTION_POOL_EXHAUSTION" for s in scenarios)

    prepare_resp = client.post(
        "/api/v1/incidents/replay/prepare",
        json={"scenario_id": "DATABASE_CONNECTION_POOL_EXHAUSTION", "speed_factor": 1.5, "limit": 60}
    )
    assert prepare_resp.status_code == 200
    prep_data = prepare_resp.json()
    assert prep_data["scenario_id"] == "DATABASE_CONNECTION_POOL_EXHAUSTION"
    assert "timeline" in prep_data
    assert len(prep_data["timeline"]) > 0
    assert "detection_delay_ms" in prep_data
    assert any(ev["stage_marker"] == "FIRST_ABNORMAL_EVENT" for ev in prep_data["timeline"])

def test_association_rule_mining():
    sample_logs = [
        "[db-service] CRITICAL: Connection pool exhausted, timeout waiting for slot",
        "[api-gateway] ERROR: HTTP 504 Gateway Timeout downstream unresponsive",
        "[order-service] ERROR: Order checkout aborted due to db timeout",
        "[auth-service] INFO: User token validated successfully",
        "[db-service] CRITICAL: Connection pool exhausted, timeout waiting for slot",
        "[api-gateway] ERROR: HTTP 504 Gateway Timeout downstream unresponsive",
        "[order-service] ERROR: Order checkout aborted due to db timeout",
        "[auth-service] INFO: User token validated successfully",
        "[payment-service] INFO: Payment captured successfully"
    ]
    resp = client.post(
        "/api/v1/ml-lab/association-rules?window_size=3&min_support=0.1&min_confidence=0.3",
        json=sample_logs
    )
    assert resp.status_code == 200
    res = resp.json()
    assert "rules" in res
    assert "total_windows_analyzed" in res
    assert res["total_windows_analyzed"] > 0
