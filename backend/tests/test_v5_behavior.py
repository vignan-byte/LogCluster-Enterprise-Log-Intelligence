import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.nexus_demo_service import NexusDemoService
from app.services.behavior_service import BehaviorService
from app.ml.baseline.behavior_baseline import BehaviorBaselineModel
from auth_helper import authenticate_client

client = TestClient(app)
authenticate_client(client)

def test_behavior_baseline_fit_and_drift():
    """Verify parametric baseline fitting, insufficient evidence thresholds, and drift scoring."""
    # 1. Insufficient evidence with small sample
    small_model = BehaviorBaselineModel()
    small_model.fit([{"message": "log 1", "level": "INFO"} for _ in range(5)])
    assert small_model.status == "INSUFFICIENT_EVIDENCE"

    # 2. Established baseline with normal events
    normal_events = NexusDemoService.generate_batch(count=120, scenario="NORMAL")
    baseline = BehaviorBaselineModel(version=1)
    baseline.fit(normal_events)
    assert baseline.status == "ESTABLISHED"
    assert baseline.normal_error_rate < 0.10
    assert len(baseline.service_distribution) >= 3

    # 3. Drift against normal traffic
    test_normal = NexusDemoService.generate_batch(count=50, scenario="NORMAL")
    drift_norm = baseline.calculate_drift_score(test_normal)
    assert drift_norm["drift_detected"] is False
    assert drift_norm["drift_score"] < 0.35

    # 4. Drift against DB pool outage
    failure_events = NexusDemoService.generate_batch(count=50, scenario="DATABASE_CONNECTION_POOL_EXHAUSTION")
    drift_fail = baseline.calculate_drift_score(failure_events)
    assert drift_fail["drift_score"] > drift_norm["drift_score"]
    assert drift_fail["drift_detected"] is True


def test_behavior_state_classification():
    """Verify system behavior classification into actionable enterprise states."""
    normal_events = NexusDemoService.generate_batch(count=100, scenario="NORMAL")
    BehaviorService.calibrate_baseline(normal_events)

    # 1. Normal classification
    norm_res = BehaviorService.classify_behavior(normal_events[:40])
    assert norm_res["behavior_state"] in ("NORMAL", "RECOVERING")

    # 2. Incident candidate on severe multi-service failure
    outage_events = NexusDemoService.generate_batch(count=50, scenario="DATABASE_CONNECTION_POOL_EXHAUSTION")
    outage_res = BehaviorService.classify_behavior(outage_events)
    assert outage_res["behavior_state"] in ("INCIDENT_CANDIDATE", "ELEVATED_ERROR")
    assert outage_res["confidence"] >= 0.70

    # 3. Insufficient evidence
    tiny_res = BehaviorService.classify_behavior([{"message": "hi", "level": "INFO"}])
    assert tiny_res["behavior_state"] == "INSUFFICIENT_EVIDENCE"


def test_unknown_pattern_discovery():
    """Verify detection of novel log templates absent from baseline vocabulary."""
    normal_events = NexusDemoService.generate_batch(count=100, scenario="NORMAL")
    BehaviorService.calibrate_baseline(normal_events)

    # Introduce synthetic novel templates
    mixed_events = normal_events[:30] + [
        {"message": "Kernel panic: VFS unable to mount root fs on unknown-block(0,0)", "service": "kernel", "level": "CRITICAL"},
        {"message": "Kernel panic: VFS unable to mount root fs on unknown-block(0,0)", "service": "kernel", "level": "CRITICAL"},
        {"message": "CustomSecurityAgent: Signature verification bypassed by admin override", "service": "security", "level": "WARN"}
    ]

    unknowns = BehaviorService.discover_unknown_patterns(mixed_events, limit=5)
    assert len(unknowns) > 0
    templates_found = [u["template"].lower() for u in unknowns]
    assert any("kernel panic" in t or "customsecurityagent" in t for t in templates_found)


def test_baselines_api_endpoints():
    """Verify REST API endpoints for baselines: current, calibrate, classify, and unknown-patterns."""
    # 1. Calibrate baseline via POST
    cal_res = client.post("/api/v1/baselines/calibrate")
    assert cal_res.status_code == 200
    cal_data = cal_res.json()
    assert "normal_error_rate" in cal_data
    assert "version" in cal_data

    # 2. Get current baseline
    cur_res = client.get("/api/v1/baselines/current")
    assert cur_res.status_code == 200
    cur_data = cur_res.json()
    assert cur_data["status"] == "ESTABLISHED"

    # 3. Classify behavior
    class_res = client.get("/api/v1/baselines/classify?sample_window=30")
    assert class_res.status_code == 200
    class_data = class_res.json()
    assert "behavior_state" in class_data
    assert "confidence" in class_data

    # 4. Unknown patterns
    patt_res = client.get("/api/v1/baselines/unknown-patterns?limit=5")
    assert patt_res.status_code == 200
    assert "patterns" in patt_res.json()
