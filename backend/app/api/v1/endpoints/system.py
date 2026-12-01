"""
LogCluster — System Runtime Information & Truthful Diagnostics Endpoint
Exposes live runtime information, migration readiness, queue telemetry,
worker availability, and on-demand diagnostics without leaking secrets.
"""
import os
import sys
import time
import psutil
from datetime import datetime, timedelta
from typing import Dict, Any, List
from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.db.session import get_db
from app.db.migrations import get_current_revision
from app.core.config import settings
from app.core.release import get_release_manifest
from app.models.job import ProcessingJob, WorkerHeartbeat

router = APIRouter()

_START_TIME = time.time()


def _collect_queue_telemetry(db: Session) -> Dict[str, Any]:
    now = datetime.utcnow()
    queued_count = db.query(ProcessingJob).filter(ProcessingJob.status == "QUEUED").count()
    running_count = db.query(ProcessingJob).filter(ProcessingJob.status == "RUNNING").count()
    failed_count = db.query(ProcessingJob).filter(ProcessingJob.status == "FAILED").count()
    completed_count = db.query(ProcessingJob).filter(ProcessingJob.status == "COMPLETED").count()

    oldest_queued = (
        db.query(ProcessingJob)
        .filter(ProcessingJob.status == "QUEUED")
        .order_by(ProcessingJob.started_at.asc())
        .first()
    )
    oldest_queued_age_sec = (
        round((now - oldest_queued.started_at).total_seconds(), 1)
        if oldest_queued and oldest_queued.started_at
        else 0.0
    )

    last_completed = (
        db.query(ProcessingJob)
        .filter(ProcessingJob.status == "COMPLETED", ProcessingJob.completed_at.isnot(None))
        .order_by(ProcessingJob.completed_at.desc())
        .first()
    )

    return {
        "queued_jobs": queued_count,
        "running_jobs": running_count,
        "failed_jobs": failed_count,
        "completed_jobs": completed_count,
        "oldest_queued_job_age_seconds": oldest_queued_age_sec,
        "last_successful_completion": (
            last_completed.completed_at.isoformat() + "Z"
            if last_completed and last_completed.completed_at
            else None
        ),
    }


@router.get("/info", response_model=Dict[str, Any])
def get_system_info(db: Session = Depends(get_db)):
    """
    Authoritative runtime information endpoint for Frontend-Backend handshake.
    Reports truthful worker availability, migration readiness, and queue telemetry.
    """
    manifest = get_release_manifest()
    uptime_sec = round(time.time() - _START_TIME, 1)
    hosted = os.getenv("LOGCLUSTER_HOSTED_WORKER") == "1"

    # 1. Database connectivity & dynamic schema revision
    db_ok = True
    db_dialect = "sqlite"
    actual_revision = "uninitialized"
    migration_ready = False
    try:
        db.execute(text("SELECT 1"))
        if db.bind:
            db_dialect = db.bind.dialect.name
        actual_revision = db.execute(text("SELECT version_num FROM alembic_version LIMIT 1")).scalar() or "uninitialized"
        migration_ready = actual_revision == manifest["database_schema_revision"]
    except Exception:
        db_ok = False

    # 2. Worker heartbeat & identity
    cutoff = datetime.utcnow() - timedelta(seconds=25)
    worker_online = False
    worker_id = None
    last_hb_iso = None
    worker_mode = "hosted_worker" if hosted else "local_fallback"
    try:
        hb = (
            db.query(WorkerHeartbeat)
            .filter(WorkerHeartbeat.status == "ACTIVE", WorkerHeartbeat.last_heartbeat >= cutoff)
            .order_by(WorkerHeartbeat.last_heartbeat.desc())
            .first()
        )
        if hb:
            worker_online = True
            worker_id = hb.worker_id
            last_hb_iso = hb.last_heartbeat.isoformat() + "Z" if hb.last_heartbeat else None
            worker_mode = f"{'hosted_worker' if hosted else 'standalone_worker'} (PID {hb.pid})"
    except Exception:
        pass

    # 3. Queue telemetry
    queue_stats = {
        "queued_jobs": 0,
        "running_jobs": 0,
        "failed_jobs": 0,
        "completed_jobs": 0,
        "oldest_queued_job_age_seconds": 0.0,
        "last_successful_completion": None,
    }
    try:
        queue_stats = _collect_queue_telemetry(db)
    except Exception:
        pass

    # 4. Truthful overall status: hosted mode MUST have an online worker and ready migrations
    if not db_ok or not migration_ready:
        overall_status = "DEGRADED"
    elif hosted and not worker_online:
        overall_status = "DEGRADED"
    elif queue_stats["oldest_queued_job_age_seconds"] > 120 and not worker_online:
        overall_status = "DEGRADED"
    else:
        overall_status = "HEALTHY"

    rss_mb = None
    try:
        rss_mb = round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 2)
    except Exception:
        pass

    return {
        "application_name": manifest["application_name"],
        "application_tagline": manifest["application_tagline"],
        "release_version": manifest["release_version"],
        "release_name": manifest["release_name"],
        "build_id": manifest["build_id"],
        "build_timestamp": manifest["build_timestamp"],
        "git_commit": manifest["git_commit"],
        "api_contract_version": manifest["api_contract_version"],
        "backend_version": manifest["backend_version"],
        "frontend_version": manifest["frontend_version"],
        "ml_engine_version": manifest["ml_engine_version"],
        "worker_version": manifest["worker_version"],
        "database_schema_revision": actual_revision,
        "expected_schema_revision": manifest["database_schema_revision"],
        "supported_capabilities": manifest["supported_capabilities"],
        "status": overall_status,
        "uptime_seconds": uptime_sec,
        "runtime": {
            "python_version": sys.version.split()[0],
            "database_connected": db_ok,
            "database_dialect": db_dialect,
            "migration_ready": migration_ready,
            "hosted_worker_mode": hosted,
            "worker_status": "ONLINE" if worker_online else ("OFFLINE" if hosted else "LOCAL_FALLBACK"),
            "worker_mode": worker_mode,
            "worker_identity": worker_id,
            "last_worker_heartbeat": last_hb_iso,
            "active_background_jobs": queue_stats["queued_jobs"] + queue_stats["running_jobs"],
            "queue_health": queue_stats,
            "memory_rss_mb": rss_mb,
            "process_id": os.getpid(),
        },
    }


@router.post("/diagnostics/run")
def run_system_diagnostics(db: Session = Depends(get_db)):
    """
    Executes an on-demand diagnostic probe across database, migrations, storage,
    ML execution readiness, worker availability, and memory usage.
    """
    manifest = get_release_manifest()
    hosted = os.getenv("LOGCLUSTER_HOSTED_WORKER") == "1"
    results: List[Dict[str, Any]] = []

    # Check 1: Database Latency & Migration Revision
    db_start = time.perf_counter()
    try:
        db.execute(text("SELECT 1"))
        actual_rev = db.execute(text("SELECT version_num FROM alembic_version LIMIT 1")).scalar() or "uninitialized"
        db_lat = round((time.perf_counter() - db_start) * 1000.0, 2)
        rev_ok = actual_rev == manifest["database_schema_revision"]
        results.append({
            "subsystem": "Database Storage",
            "component": "SQLite WAL Engine & Migrations",
            "status": "HEALTHY" if rev_ok else "DEGRADED",
            "metric": f"{db_lat} ms query latency (rev: {actual_rev})",
            "details": "Schema synchronized" if rev_ok else f"Expected revision {manifest['database_schema_revision']}, got {actual_rev}",
        })
    except Exception:
        results.append({
            "subsystem": "Database Storage",
            "component": "SQLite Engine",
            "status": "OFFLINE",
            "metric": "Query Failed",
            "details": "Database connectivity check failed.",
        })

    # Check 2: Storage Directory Writeability
    try:
        test_path = os.path.join(str(settings.DATA_DIR), ".diag_test.tmp")
        with open(test_path, "w", encoding="utf-8") as f:
            f.write("diag_ok")
        if os.path.exists(test_path):
            os.remove(test_path)
        results.append({
            "subsystem": "File Storage",
            "component": "Dataset Storage Volume",
            "status": "HEALTHY",
            "metric": "Read/Write Verified",
            "details": "Local application storage writable",
        })
    except Exception:
        results.append({
            "subsystem": "File Storage",
            "component": "Dataset Storage Volume",
            "status": "DEGRADED",
            "metric": "Write Restricted",
            "details": "Storage write probe failed.",
        })

    # Check 3: ML Engine & Scikit-Learn Runtime
    try:
        from sklearn.cluster import KMeans
        import scipy.sparse as sp
        dummy_X = sp.csr_matrix([[1.0, 0.0], [0.0, 1.0], [1.0, 1.0], [0.0, 0.0]])
        km = KMeans(n_clusters=2, n_init=2, random_state=42).fit(dummy_X)
        results.append({
            "subsystem": "Machine Learning",
            "component": "Unsupervised Clustering & Anomaly Engine",
            "status": "HEALTHY",
            "metric": f"{len(km.labels_)} vectors clustered",
            "details": f"Engine Version {manifest['ml_engine_version']}",
        })
    except Exception:
        results.append({
            "subsystem": "Machine Learning",
            "component": "Unsupervised Engine",
            "status": "DEGRADED",
            "metric": "ML Initialization Warning",
            "details": "Scikit-learn runtime probe failed.",
        })

    # Check 4: Background Worker Availability & Queue Health
    cutoff = datetime.utcnow() - timedelta(seconds=25)
    try:
        hb = (
            db.query(WorkerHeartbeat)
            .filter(WorkerHeartbeat.status == "ACTIVE", WorkerHeartbeat.last_heartbeat >= cutoff)
            .order_by(WorkerHeartbeat.last_heartbeat.desc())
            .first()
        )
        queue_stats = _collect_queue_telemetry(db)
        if hb:
            results.append({
                "subsystem": "Background Processing",
                "component": "Hosted Worker Queue Consumer" if hosted else "Standalone Worker Queue Consumer",
                "status": "HEALTHY",
                "metric": f"Heartbeat active (PID {hb.pid}) | Completed: {queue_stats['completed_jobs']}",
                "details": f"Queued: {queue_stats['queued_jobs']}, Running: {queue_stats['running_jobs']}, Failed: {queue_stats['failed_jobs']}",
            })
        else:
            results.append({
                "subsystem": "Background Processing",
                "component": "Hosted Worker" if hosted else "Local Fallback Executor",
                "status": "DEGRADED" if hosted else "HEALTHY",
                "metric": "Worker offline (no active heartbeat)" if hosted else "Local one-shot fallback active",
                "details": (
                    f"Hosted worker is required when LOGCLUSTER_HOSTED_WORKER=1. Queued: {queue_stats['queued_jobs']}"
                    if hosted
                    else f"Standalone daemon not active; tasks execute via local fallback. Completed: {queue_stats['completed_jobs']}"
                ),
            })
    except Exception:
        results.append({
            "subsystem": "Background Processing",
            "component": "Job Worker",
            "status": "DEGRADED",
            "metric": "Status Query Error",
            "details": "Failed to inspect worker queue health.",
        })

    # Check 5: Memory & Resource Allocation
    try:
        proc = psutil.Process(os.getpid())
        mem_mb = round(proc.memory_info().rss / (1024 * 1024), 2)
        results.append({
            "subsystem": "Compute Resources",
            "component": "Memory Utilization",
            "status": "HEALTHY" if mem_mb < 450 else "DEGRADED",
            "metric": f"{mem_mb} MB Resident RSS",
            "details": f"Python {sys.version.split()[0]} Runtime",
        })
    except Exception:
        pass

    overall = "HEALTHY"
    if any(r["status"] == "OFFLINE" for r in results):
        overall = "OFFLINE"
    elif any(r["status"] == "DEGRADED" for r in results):
        overall = "DEGRADED"

    # Backward-compatible probes mapping expected by UI/tests
    probes = {
        "database": {"status": results[0]["status"]},
        "storage": {"status": results[1]["status"], "writeable": results[1]["status"] == "HEALTHY"},
        "ml_engine": {"status": results[2]["status"]},
        "worker": {
            "status": results[3]["status"],
            "active_jobs": db.query(ProcessingJob).filter(ProcessingJob.status.in_(["QUEUED", "RUNNING"])).count(),
        },
    }

    return {
        "release_version": manifest["release_version"],
        "build_id": manifest["build_id"],
        "system_status": overall,
        "overall_status": overall,
        "checks_total": len(results),
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "probes": probes,
        "diagnostics": results,
        "checks": results,
    }
