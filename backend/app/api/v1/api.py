from fastapi import APIRouter
from app.api.v1.endpoints import (
    auth,
    health,
    system,
    datasets,
    logs,
    clustering,
    anomalies,
    visualizations,
    experiments,
    reports,
    settings,
    investigations,
    jobs,
    live,
    ingest,
    baselines,
    incidents,
    incident_lab,
    ml_lab,
    nexus_commerce
)

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["Authentication & Access Control"])
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(system.router, prefix="/system", tags=["System Runtime & Diagnostics"])
api_router.include_router(ingest.router, prefix="/ingest", tags=["External Ingestion"])
api_router.include_router(nexus_commerce.router, prefix="/nexus-commerce", tags=["NEXUS Real E-Commerce"])
api_router.include_router(live.router, prefix="/live", tags=["Live Ingestion & NEXUS"])
api_router.include_router(baselines.router, prefix="/baselines", tags=["Behavior Intelligence & Baselines"])
api_router.include_router(incidents.router, prefix="/incidents", tags=["Incident Candidates & SRE Intelligence"])
api_router.include_router(incident_lab.router, prefix="/incident-lab", tags=["Interactive Incident Lab"])
api_router.include_router(ml_lab.router, prefix="/ml-lab", tags=["ML Execution Lab & Model Advisor"])
api_router.include_router(datasets.router, prefix="/datasets", tags=["Datasets"])
api_router.include_router(logs.router, prefix="/logs", tags=["Logs"])
api_router.include_router(clustering.router, prefix="/clustering", tags=["Clustering"])
api_router.include_router(anomalies.router, prefix="/anomalies", tags=["Anomaly Detection"])
api_router.include_router(visualizations.router, prefix="/visualizations", tags=["Visualizations"])
api_router.include_router(experiments.router, prefix="/experiments", tags=["Model Experiments"])
api_router.include_router(investigations.router, prefix="/investigations", tags=["Pattern & Incident Intelligence"])
api_router.include_router(jobs.router, prefix="/jobs", tags=["Background Jobs"])
api_router.include_router(reports.router, prefix="/reports", tags=["Reports & Exports"])
api_router.include_router(settings.router, prefix="/settings", tags=["Settings"])
