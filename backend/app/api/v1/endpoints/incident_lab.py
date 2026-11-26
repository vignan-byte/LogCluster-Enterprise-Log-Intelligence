import logging
from typing import Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Query, Body

from app.services.incident_lab_service import IncidentLabService

logger = logging.getLogger("app.api.v1.endpoints.incident_lab")

router = APIRouter()

@router.get("/scenarios")
def list_scenarios():
    """Lists all 10 pre-engineered enterprise incident laboratory scenarios."""
    scenarios = IncidentLabService.list_scenarios()
    return {
        "count": len(scenarios),
        "scenarios": scenarios
    }

@router.post("/run")
def run_scenario(
    scenario_id: str = Query(..., description="ID or internal code of the scenario (e.g. scenario-3-db-starvation)"),
    sample_size: int = Query(default=35, ge=10, le=100)
):
    """
    Executes a complete 5-phase Incident Lab walkthrough:
    Phase 1: Baseline Generation -> Phase 2: Fault Injection -> Phase 3: ML Detection -> Phase 4: Troubleshooting -> Phase 5: Closed-Loop Recovery.
    """
    try:
        return IncidentLabService.run_full_scenario(scenario_id=scenario_id, sample_size=sample_size)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Incident lab run failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/reset")
def reset_lab():
    """Restores the Incident Lab environment to a clean normal operational baseline."""
    return IncidentLabService.reset_environment()
