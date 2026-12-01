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
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import or_, text

from app.core.security import get_optional_user
from app.db.session import get_db
from app.db.migrations import get_current_revision
from app.core.config import settings
from app.core.release import get_release_manifest
from app.models.dataset import Dataset
from app.models.job import ProcessingJob, WorkerHeartbeat
from app.models.log_record import LogRecord
from app.models.user import UserAccount
from app.models.versioned_results import IncidentCandidate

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
        "capability_flags": manifest["capability_flags"],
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


@router.get("/search")
def global_search(
    q: str = Query(..., min_length=1, max_length=100),
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Global search across permitted datasets, log messages, and platform modules."""
    term = q.strip()
    term_lower = term.lower()

    modules = [
        {"title": "Mission Control", "route": "/", "keywords": "dashboard overview kpi health"},
        {"title": "NEXUS Commerce", "route": "/commerce", "keywords": "store cart checkout payment orders faults"},
        {"title": "Dataset Management", "route": "/datasets", "keywords": "upload csv json log txt seed"},
        {"title": "Log Explorer", "route": "/logs", "keywords": "search regex filter export timestamps"},
        {"title": "Cluster Intelligence", "route": "/clusters", "keywords": "kmeans dbscan hierarchical kmedoids elbow"},
        {"title": "Anomaly Center", "route": "/anomalies", "keywords": "isolation forest lof outlier"},
        {"title": "Visualization Studio", "route": "/visualizations", "keywords": "pca svd tsne umap scatter plot"},
        {"title": "Behavior Baselines", "route": "/baselines", "keywords": "drift calibrate unknown patterns"},
        {"title": "Incident Intelligence", "route": "/incidents", "keywords": "correlation recovery root cause"},
        {"title": "Model Comparison", "route": "/experiments", "keywords": "experiments benchmark matrix"},
        {"title": "ML Execution Lab", "route": "/ml-lab", "keywords": "tfidf similarity association rules"},
        {"title": "Reports & Exports", "route": "/reports", "keywords": "pdf csv json download"},
        {"title": "Settings & Diagnostics", "route": "/settings", "keywords": "theme auth api keys version diagnostics"},
    ]
    matched_modules = [
        m for m in modules if term_lower in m["title"].lower() or term_lower in m["keywords"]
    ][:5]

    ds_q = db.query(Dataset)
    if user is None:
        ds_q = ds_q.filter(Dataset.is_public_demo == True)
    elif user.role != "ADMIN":
        ds_q = ds_q.filter(or_(Dataset.is_public_demo == True, Dataset.owner_id == user.id))
    permitted_ds = ds_q.all()
    permitted_ids = [d.id for d in permitted_ds]

    matched_datasets = [
        {"id": d.id, "name": d.name, "format": d.format_type, "parsed_count": d.parsed_count}
        for d in permitted_ds
        if term_lower in (d.name or "").lower() or term_lower in (d.original_filename or "").lower()
    ][:6]

    matched_logs = []
    if permitted_ids:
        esc = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        logs = (
            db.query(LogRecord)
            .filter(
                LogRecord.dataset_id.in_(permitted_ids),
                or_(
                    LogRecord.message.ilike(f"%{esc}%", escape="\\"),
                    LogRecord.service.ilike(f"%{esc}%", escape="\\"),
                ),
            )
            .limit(8)
            .all()
        )
        matched_logs = [
            {
                "id": r.id,
                "dataset_id": r.dataset_id,
                "line_number": r.line_number,
                "level": r.level,
                "service": r.service,
                "message": (r.message or "")[:120],
            }
            for r in logs
        ]

    return {
        "query": term,
        "modules": matched_modules,
        "datasets": matched_datasets,
        "logs": matched_logs,
    }


@router.get("/notifications")
def get_real_notifications(
    limit: int = Query(15, ge=1, le=50),
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Returns genuine operational notifications derived strictly from real jobs and incidents."""
    ds_q = db.query(Dataset.id)
    if user is None:
        ds_q = ds_q.filter(Dataset.is_public_demo == True)
    elif user.role != "ADMIN":
        ds_q = ds_q.filter(or_(Dataset.is_public_demo == True, Dataset.owner_id == user.id))
    permitted_ids = {r[0] for r in ds_q.all()} | {"system", None, ""}

    notifications: List[Dict[str, Any]] = []
    jobs = db.query(ProcessingJob).order_by(ProcessingJob.started_at.desc()).limit(limit).all()
    for j in jobs:
        if user and user.role == "ADMIN" or j.dataset_id in permitted_ids:
            sev = "ERROR" if j.status == "FAILED" else ("INFO" if j.status == "COMPLETED" else "WARN")
            notifications.append({
                "id": f"job-{j.id}",
                "kind": "JOB",
                "severity": sev,
                "title": f"{j.job_type} — {j.status}",
                "message": j.error_message or j.phase or f"Job {j.id[:8]} ({j.status})",
                "route": "/",
                "timestamp": (j.completed_at or j.started_at).isoformat() + "Z" if (j.completed_at or j.started_at) else None,
            })

    incs = db.query(IncidentCandidate).order_by(IncidentCandidate.created_at.desc()).limit(10).all()
    for inc in incs:
        if user and user.role == "ADMIN" or inc.dataset_id in permitted_ids:
            notifications.append({
                "id": f"inc-{inc.id}",
                "kind": "INCIDENT",
                "severity": inc.severity,
                "title": f"Incident {inc.status}: {inc.service}",
                "message": inc.title,
                "route": f"/incidents?selected={inc.id}",
                "timestamp": inc.created_at.isoformat() + "Z" if inc.created_at else None,
            })

    notifications.sort(key=lambda x: x.get("timestamp") or "", reverse=True)
    return {"count": len(notifications[:limit]), "items": notifications[:limit]}
