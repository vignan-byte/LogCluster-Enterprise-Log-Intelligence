import os
import time
import tempfile
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.db.session import get_db
from app.core.config import settings
from app.core.release import get_release_manifest, is_umap_available
from app.models.job import WorkerHeartbeat, ProcessingJob

router = APIRouter()


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    """Liveness probe: checks basic service and DB availability."""
    db_status = "healthy"
    try:
        db.execute(text("SELECT 1"))
    except Exception as e:
        db_status = f"unhealthy: {str(e)}"

    reducers = ["svd", "tsne", "pca"]
    if is_umap_available():
        reducers.append("umap")

    return {
        "status": "ok",
        "service": "LogCluster API",
        "version": settings.VERSION,
        "database": db_status,
        "supported_algorithms": {
            "clustering": ["kmeans", "minibatch_kmeans", "kmedoids", "dbscan", "hierarchical"],
            "anomaly_detection": ["isolation_forest", "lof"],
            "dimensionality_reduction": reducers,
        },
    }


@router.get("/ready")
def readiness_check(db: Session = Depends(get_db)):
    """
    Readiness probe: verifies database connectivity, migration revision,
    storage writeability, and background worker availability.
    Hosted mode without an active worker heartbeat reports DEGRADED/NOT_READY.
    """
    probes = {}
    is_ready = True
    hosted = os.getenv("LOGCLUSTER_HOSTED_WORKER") == "1"
    expected_rev = get_release_manifest()["database_schema_revision"]

    # 1. Database & Migration Probe
    db_start = time.perf_counter()
    try:
        db.execute(text("SELECT 1"))
        rev = db.execute(text("SELECT version_num FROM alembic_version LIMIT 1")).scalar() or "uninitialized"
        db_latency_ms = round((time.perf_counter() - db_start) * 1000.0, 2)
        mig_ok = rev == expected_rev
        if not mig_ok:
            is_ready = False
        probes["database"] = {
            "status": "UP" if mig_ok else "DEGRADED",
            "latency_ms": db_latency_ms,
            "dialect": db.bind.dialect.name if db.bind else "unknown",
            "schema_revision": rev,
            "migration_ready": mig_ok,
        }
    except Exception:
        is_ready = False
        probes["database"] = {
            "status": "DOWN",
            "error": "Database connectivity probe failed",
        }

    # 2. Storage Directory Writeability Probe
    try:
        raw_dir = getattr(settings, "DATA_DIR", tempfile.gettempdir())
        test_dir = str(raw_dir)
        os.makedirs(test_dir, exist_ok=True)
        test_file = os.path.join(test_dir, f".ready_check_{os.getpid()}_{int(time.time())}.tmp")
        with open(test_file, "w", encoding="utf-8") as f:
            f.write("ready_ok")
        if os.path.exists(test_file):
            os.remove(test_file)
        probes["storage"] = {
            "status": "UP",
            "writeable": True,
        }
    except Exception:
        is_ready = False
        probes["storage"] = {
            "status": "DOWN",
            "writeable": False,
        }

    # 3. Background Processing Probe
    try:
        cutoff = datetime.utcnow() - timedelta(seconds=25)
        active_worker = (
            db.query(WorkerHeartbeat)
            .filter(WorkerHeartbeat.status == "ACTIVE", WorkerHeartbeat.last_heartbeat >= cutoff)
            .order_by(WorkerHeartbeat.last_heartbeat.desc())
            .first()
        )
        queued_jobs = db.query(ProcessingJob).filter(ProcessingJob.status == "QUEUED").count()
        running_jobs = db.query(ProcessingJob).filter(ProcessingJob.status == "RUNNING").count()

        if active_worker:
            worker_info = {
                "status": "UP",
                "mode": "hosted_worker" if hosted else "standalone_worker",
                "worker_id": active_worker.worker_id,
                "pid": active_worker.pid,
                "last_heartbeat": active_worker.last_heartbeat.isoformat() if active_worker.last_heartbeat else None,
                "queued_jobs": queued_jobs,
                "running_jobs": running_jobs,
            }
        elif hosted:
            is_ready = False
            worker_info = {
                "status": "DOWN",
                "mode": "hosted_worker",
                "description": "Hosted worker heartbeat missing while LOGCLUSTER_HOSTED_WORKER=1.",
                "queued_jobs": queued_jobs,
                "running_jobs": running_jobs,
            }
        else:
            worker_info = {
                "status": "UP",
                "mode": "local_fallback",
                "description": "No standalone worker heartbeat in last 25s; jobs execute via local one-shot fallback.",
                "queued_jobs": queued_jobs,
                "running_jobs": running_jobs,
            }
        probes["background_processing"] = worker_info
    except Exception:
        is_ready = False
        probes["background_processing"] = {
            "status": "DOWN",
            "mode": "hosted_worker" if hosted else "local_fallback",
        }

    status_code = status.HTTP_200_OK if is_ready else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(
        status_code=status_code,
        content={
            "status": "READY" if is_ready else "NOT_READY",
            "service": "LogCluster API",
            "version": settings.VERSION,
            "probes": probes,
        },
    )
