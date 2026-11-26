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
from app.models.job import WorkerHeartbeat

router = APIRouter()


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    """Liveness probe: returns basic service availability."""
    db_status = "healthy"
    try:
        db.execute(text("SELECT 1"))
    except Exception as e:
        db_status = f"unhealthy: {str(e)}"

    return {
        "status": "ok",
        "service": "LogCluster API",
        "version": settings.VERSION,
        "database": db_status,
        "supported_algorithms": {
            "clustering": ["kmeans", "kmedoids", "dbscan", "hierarchical"],
            "anomaly_detection": ["isolation_forest", "lof"],
            "dimensionality_reduction": ["svd", "tsne", "pca", "umap"]
        }
    }


@router.get("/ready")
def readiness_check(db: Session = Depends(get_db)):
    """
    Readiness probe: verifies all critical platform subsystems before serving traffic:
    1. Database connectivity & query execution time
    2. Data storage writeability
    3. Background worker heartbeat & mode (standalone or embedded fallback)
    """
    probes = {}
    is_ready = True

    # 1. Database Probe
    db_start = time.perf_counter()
    try:
        db.execute(text("SELECT 1"))
        db_latency_ms = round((time.perf_counter() - db_start) * 1000.0, 2)
        probes["database"] = {
            "status": "UP",
            "latency_ms": db_latency_ms,
            "dialect": db.bind.dialect.name if db.bind else "unknown"
        }
    except Exception as exc:
        is_ready = False
        probes["database"] = {
            "status": "DOWN",
            "error": str(exc)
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
            "path": str(test_dir),
            "writeable": True
        }
    except Exception as exc:
        is_ready = False
        probes["storage"] = {
            "status": "DOWN",
            "error": str(exc),
            "writeable": False
        }

    # 3. Background Processing Probe
    try:
        cutoff = datetime.utcnow() - timedelta(seconds=30)
        active_worker = db.query(WorkerHeartbeat).filter(
            WorkerHeartbeat.last_heartbeat >= cutoff
        ).order_by(WorkerHeartbeat.last_heartbeat.desc()).first()

        if active_worker:
            worker_info = {
                "status": "UP",
                "mode": "standalone_worker",
                "worker_id": active_worker.worker_id,
                "hostname": active_worker.hostname,
                "pid": active_worker.pid,
                "last_heartbeat": active_worker.last_heartbeat.isoformat() if active_worker.last_heartbeat else None
            }
        else:
            worker_info = {
                "status": "UP",
                "mode": "embedded_fallback",
                "description": "No standalone worker heartbeat in last 30s. Background jobs execute via embedded worker thread."
            }
        probes["background_processing"] = worker_info
    except Exception as exc:
        probes["background_processing"] = {
            "status": "DEGRADED",
            "mode": "embedded_fallback",
            "warning": str(exc)
        }

    status_code = status.HTTP_200_OK if is_ready else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(
        status_code=status_code,
        content={
            "status": "READY" if is_ready else "NOT_READY",
            "service": "LogCluster API",
            "version": settings.VERSION,
            "probes": probes
        }
    )
