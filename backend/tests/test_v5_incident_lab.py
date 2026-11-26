import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.incident_lab_service import IncidentLabService, SCENARIOS

client = TestClient(app)

def test_incident_lab_scenario_catalog():
    """Verify that all 10 pre-engineered scenarios exist with comprehensive metadata."""
    scenarios = IncidentLabService.list_scenarios()
    assert len(scenarios) == 10
    
    # Check required fields
    for sc in scenarios:
        assert "id" in sc
        assert "name" in sc
        assert "category" in sc
        assert "severity" in sc
        assert len(sc["target_services"]) >= 1
        assert len(sc["learning_objective"]) > 10


def test_incident_lab_scenario_run_e2e():
    """Verify complete 5-phase interactive execution of Database Starvation scenario."""
    res = IncidentLabService.run_full_scenario("scenario-3-db-starvation", sample_size=30)
    assert res is not None
    assert "phase_results" in res

    pr = res["phase_results"]
    # Phase 1: Baseline
    assert pr["phase_1_baseline"]["status"] == "ESTABLISHED"

    # Phase 2: Fault Injection
    assert pr["phase_2_fault_injection"]["fault_type"] == "DATABASE_CONNECTION_POOL_EXHAUSTION"

    # Phase 3: ML Detection
    assert pr["phase_3_ml_detection"]["incident_detected"] is True
    assert pr["phase_3_ml_detection"]["severity"] in ("HIGH", "CRITICAL")
    assert "evidence" in pr["phase_3_ml_detection"]

    # Phase 4: Troubleshooting
    assert "steps" in pr["phase_4_troubleshooting"]
    assert len(pr["phase_4_troubleshooting"]["steps"]) >= 2

    # Phase 5: Closed-Loop Recovery
    assert pr["phase_5_recovery_verification"]["recovery_verified"] is True


def test_incident_lab_reset():
    """Verify resetting Incident Lab clears state back to normal."""
    res = IncidentLabService.reset_environment()
    assert res["status"] == "RESET_SUCCESS"


def test_incident_lab_api_endpoints():
    """Verify REST endpoints for incident lab: scenarios catalog, run, and reset."""
    # 1. Scenarios
    cat_res = client.get("/api/v1/incident-lab/scenarios")
    assert cat_res.status_code == 200
    cat_data = cat_res.json()
    assert cat_data["count"] == 10

    # 2. Run scenario via POST
    run_res = client.post("/api/v1/incident-lab/run?scenario_id=scenario-4-payment-outage&sample_size=25")
    assert run_res.status_code == 200
    run_data = run_res.json()
    assert "phase_results" in run_data
    assert run_data["scenario"]["id"] == "scenario-4-payment-outage"

    # 3. Reset
    reset_res = client.post("/api/v1/incident-lab/reset")
    assert reset_res.status_code == 200
    assert reset_res.json()["status"] == "RESET_SUCCESS"
