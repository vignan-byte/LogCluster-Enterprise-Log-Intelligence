import os
import uuid
import json
import inspect
import logging
import threading
from datetime import datetime, timedelta
from typing import Callable, Any, Optional, Dict, List
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy.exc import IntegrityError

from app.db.session import SessionLocal
from app.db.retry import run_with_sqlite_retry, is_sqlite_lock_error
from app.models.job import ProcessingJob, WorkerHeartbeat

logger = logging.getLogger("app.services.job_service")


class JobConflictError(Exception):
    """Raised when a conflicting job is already executing for the same dataset and task."""
    pass


class JobCancelledError(Exception):
    """Raised when a job has been cancelled by user request."""
    pass


def _sanitize_public_error(exc_or_msg: Any) -> str:
    """Return a clean user-facing error summary without leaking raw SQL or stack traces."""
    raw = str(exc_or_msg or "Background job execution failed.").strip()
    lower = raw.lower()
    if "database is locked" in lower or "database table is locked" in lower:
        return "Database busy during concurrent write; operation retried and failed."
    if "[sql:" in lower:
        raw = raw.split("[SQL:")[0].strip()
    if "\n" in raw:
        raw = raw.splitlines()[0].strip()
    return raw[:500] or "Background job execution failed."


def build_bounded_result_summary(result: Any, max_bytes: int = 7500) -> Optional[str]:
    """
    Serializes a bounded, always-valid JSON summary for ProcessingJob.result_summary.
    Never slices a JSON string arbitrarily in the middle.
    """
    if result is None:
        return None

    if hasattr(result, "model_dump"):
        data = result.model_dump()
    elif isinstance(result, dict):
        data = dict(result)
    elif isinstance(result, (list, str, int, float, bool)):
        data = {"output": result}
    else:
        data = {"output": str(result)}

    if not isinstance(data, dict):
        return json.dumps({"output": data}, default=str)

    # Strip bulky coordinate arrays that are stored in ProjectionResult and fetched via /visualizations/{id}
    summary = dict(data)
    if "points" in summary and isinstance(summary["points"], list):
        summary["points_omitted_count"] = len(summary["points"])
        summary["points"] = summary["points"][:10]

    encoded = json.dumps(summary, default=str)
    if len(encoded.encode("utf-8")) <= max_bytes:
        return encoded

    # Progressive structured trimming while keeping valid JSON
    if "dendrogram" in summary:
        summary["dendrogram"] = {"omitted": True}
    if "cluster_summaries" in summary and isinstance(summary["cluster_summaries"], list):
        trimmed_clusters = []
        for c in summary["cluster_summaries"][:10]:
            if isinstance(c, dict):
                trimmed_clusters.append({
                    "cluster_id": c.get("cluster_id"),
                    "name": c.get("name"),
                    "size": c.get("size"),
                    "percentage": c.get("percentage"),
                    "dominant_level": c.get("dominant_level"),
                    "dominant_service": c.get("dominant_service"),
                })
        summary["cluster_summaries"] = trimmed_clusters
    if "top_anomalies" in summary and isinstance(summary["top_anomalies"], list):
        trimmed_anoms = []
        for a in summary["top_anomalies"][:5]:
            if isinstance(a, dict):
                trimmed_anoms.append({
                    "id": a.get("id"),
                    "line_number": a.get("line_number"),
                    "level": a.get("level"),
                    "service": a.get("service"),
                    "anomaly_score": a.get("anomaly_score"),
                    "outlier_type": a.get("outlier_type"),
                })
        summary["top_anomalies"] = trimmed_anoms
    if "points" in summary:
        summary["points"] = []

    encoded = json.dumps(summary, default=str)
    if len(encoded.encode("utf-8")) <= max_bytes:
        return encoded

    # Minimal guaranteed valid JSON summary
    minimal = {
        k: summary[k]
        for k in (
            "dataset_id",
            "experiment_id",
            "algorithm",
            "method",
            "status",
            "n_clusters",
            "total_events",
            "anomalies_detected",
            "anomaly_percentage",
            "total_points",
            "execution_time_ms",
            "silhouette_score",
            "items_processed",
        )
        if k in summary
    }
    minimal["summary_truncated"] = True
    return json.dumps(minimal, default=str)


class JobService:
    _embedded_executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="logcluster-inline")
    _submit_lock = threading.Lock()

    @classmethod
    def is_worker_active(cls) -> bool:
        """Checks if a continuous background worker (hosted or standalone) sent a recent ACTIVE heartbeat."""
        db = SessionLocal()
        try:
            threshold = datetime.utcnow() - timedelta(seconds=20)
            active_worker = db.query(WorkerHeartbeat).filter(
                WorkerHeartbeat.status == "ACTIVE",
                WorkerHeartbeat.last_heartbeat >= threshold,
            ).first()
            return active_worker is not None
        except Exception:
            return False
        finally:
            db.close()

    @classmethod
    def check_conflict(cls, dataset_id: str, job_type: str) -> None:
        """
        Checks the authoritative database state for an active QUEUED or RUNNING job
        for the same (dataset_id, job_type).
        """
        target_ds = dataset_id or "system"
        db = SessionLocal()
        try:
            active_db_job = db.query(ProcessingJob).filter(
                ProcessingJob.dataset_id == target_ds,
                ProcessingJob.job_type == job_type,
                ProcessingJob.status.in_(["QUEUED", "RUNNING"]),
            ).first()
            if active_db_job:
                raise JobConflictError(
                    f"A {job_type} job ({active_db_job.id}) is already active in status '{active_db_job.status}'."
                )
        finally:
            db.close()

    @classmethod
    def submit_task(
        cls,
        job_type: str,
        dataset_id: str,
        payload: Optional[Dict[str, Any]] = None,
        max_retries: int = 2,
    ) -> str:
        """
        Submits a durable queued background task backed by payload_json.
        Atomic conflict check + insert prevents concurrent duplicate submissions.
        If not in hosted worker mode and no standalone worker is active, dispatches
        a one-shot embedded LogClusterWorker execution without faking a continuous heartbeat.
        """
        target_ds = dataset_id or "system"
        job_id = str(uuid.uuid4())
        payload_str = json.dumps(payload or {})

        with cls._submit_lock:
            cls.check_conflict(target_ds, job_type)
            db = SessionLocal()
            try:
                now = datetime.utcnow()
                job = ProcessingJob(
                    id=job_id,
                    dataset_id=target_ds,
                    job_type=job_type,
                    execution_mode="DURABLE_QUEUE",
                    status="QUEUED",
                    progress=0,
                    phase="Queued in job queue",
                    payload_json=payload_str,
                    max_retries=max_retries,
                    retry_count=0,
                    started_at=now,
                    updated_at=now,
                )
                db.add(job)
                db.commit()
            except IntegrityError:
                db.rollback()
                raise JobConflictError(
                    f"A {job_type} job is already active for dataset '{target_ds}'."
                )
            finally:
                db.close()

        # Dispatch to embedded one-shot worker only when NOT in hosted mode and no daemon worker is online
        if os.getenv("LOGCLUSTER_HOSTED_WORKER") != "1" and not cls.is_worker_active():
            def run_embedded():
                from app.worker import LogClusterWorker
                worker = LogClusterWorker(
                    worker_id=f"embedded-oneshot-{job_id[:8]}",
                    register_signals=False,
                )
                worker.run_single_job(job_id)

            cls._embedded_executor.submit(run_embedded)

        return job_id

    @classmethod
    def submit_job(
        cls,
        target_func: Callable[..., Any],
        job_type: str = "COMPUTE",
        *args: Any,
        dataset_id: Optional[str] = None,
        max_retries: int = 2,
        **kwargs: Any,
    ) -> str:
        """
        Inline callable dispatch (LEGACY_INLINE mode) for tests and local utility tasks.
        Tagged execution_mode='LEGACY_INLINE' so the continuous queue consumer never acquires it.
        Supports cooperative cancellation, SQLite lock retries, and bounded retries on transient failure.
        """
        target_ds = dataset_id or "system"
        job_id = str(uuid.uuid4())

        with cls._submit_lock:
            cls.check_conflict(target_ds, job_type)
            db = SessionLocal()
            try:
                now = datetime.utcnow()
                job = ProcessingJob(
                    id=job_id,
                    dataset_id=target_ds,
                    job_type=job_type,
                    execution_mode="LEGACY_INLINE",
                    status="QUEUED",
                    progress=0,
                    phase="Queued in inline executor",
                    max_retries=max_retries,
                    retry_count=0,
                    started_at=now,
                    updated_at=now,
                )
                db.add(job)
                db.commit()
            except IntegrityError:
                db.rollback()
                raise JobConflictError(
                    f"A {job_type} job is already active for dataset '{target_ds}'."
                )
            finally:
                db.close()

        def worker_runner():
            inline_worker_id = f"inline-executor-{job_id[:8]}"
            attempt = 0

            while True:
                # Atomically transition QUEUED -> RUNNING (abort if already cancelled)
                def _acquire():
                    a_db = SessionLocal()
                    try:
                        now = datetime.utcnow()
                        rows = a_db.query(ProcessingJob).filter(
                            ProcessingJob.id == job_id,
                            ProcessingJob.status == "QUEUED",
                            ProcessingJob.cancellation_requested == False,
                        ).update({
                            ProcessingJob.status: "RUNNING",
                            ProcessingJob.worker_id: inline_worker_id,
                            ProcessingJob.progress: 5,
                            ProcessingJob.phase: "Executing workload",
                            ProcessingJob.updated_at: now,
                        })
                        a_db.commit()
                        return rows == 1
                    except Exception:
                        a_db.rollback()
                        raise
                    finally:
                        a_db.close()

                acquired = run_with_sqlite_retry(_acquire, op_name="inline_acquire")
                if not acquired:
                    return

                def progress_cb(pct: int, phase_txt: str = ""):
                    def _update_prog():
                        p_db = SessionLocal()
                        try:
                            p_job = p_db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                            if p_job and (p_job.cancellation_requested or p_job.status == "CANCELLED"):
                                raise JobCancelledError("Job was cancelled by user.")
                            if p_job:
                                p_job.progress = min(max(int(pct), 0), 99)
                                if phase_txt:
                                    p_job.phase = phase_txt[:100]
                                p_job.updated_at = datetime.utcnow()
                                p_db.commit()
                        except JobCancelledError:
                            p_db.rollback()
                            raise
                        except Exception:
                            p_db.rollback()
                            raise
                        finally:
                            p_db.close()

                    run_with_sqlite_retry(_update_prog, op_name="inline_progress")

                call_kwargs = dict(kwargs)
                sig = inspect.signature(target_func)
                if "progress_callback" in sig.parameters:
                    call_kwargs["progress_callback"] = progress_cb

                try:
                    res = target_func(*args, **call_kwargs)

                    # Re-check cancellation before publishing completion
                    def _finalize_ok():
                        c_db = SessionLocal()
                        try:
                            j = c_db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                            if not j:
                                return
                            if j.cancellation_requested or j.status == "CANCELLED":
                                raise JobCancelledError("Job was cancelled by user.")
                            j.status = "COMPLETED"
                            j.progress = 100
                            j.phase = "Completed successfully"
                            j.completed_at = datetime.utcnow()
                            j.updated_at = j.completed_at
                            j.error_message = None
                            j.result_summary = build_bounded_result_summary(res)
                            c_db.commit()
                        except Exception:
                            c_db.rollback()
                            raise
                        finally:
                            c_db.close()

                    run_with_sqlite_retry(_finalize_ok, op_name="inline_complete")
                    return

                except JobCancelledError:
                    def _finalize_cancel():
                        c_db = SessionLocal()
                        try:
                            j = c_db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                            if j:
                                j.status = "CANCELLED"
                                j.phase = "Cancelled"
                                j.error_message = "Job cancelled by user request."
                                j.completed_at = datetime.utcnow()
                                j.updated_at = j.completed_at
                                c_db.commit()
                        finally:
                            c_db.close()

                    run_with_sqlite_retry(_finalize_cancel, op_name="inline_cancel")
                    return

                except Exception as exc:
                    retryable = not isinstance(exc, (ValueError, KeyError, TypeError, json.JSONDecodeError))
                    if retryable and attempt < max_retries:
                        attempt += 1
                        def _schedule_retry():
                            r_db = SessionLocal()
                            try:
                                j = r_db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                                if j and not j.cancellation_requested:
                                    j.retry_count = attempt
                                    j.status = "QUEUED"
                                    j.worker_id = None
                                    j.phase = f"Retrying inline execution ({attempt}/{max_retries})"
                                    j.error_message = _sanitize_public_error(exc)
                                    j.updated_at = datetime.utcnow()
                                    r_db.commit()
                                    return True
                                return False
                            finally:
                                r_db.close()

                        if run_with_sqlite_retry(_schedule_retry, op_name="inline_retry"):
                            continue

                    logger.error(f"Inline job {job_id} failed: {exc}", exc_info=True)
                    def _finalize_fail():
                        f_db = SessionLocal()
                        try:
                            j = f_db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                            if j:
                                j.status = "FAILED"
                                j.phase = "Failed"
                                j.error_message = _sanitize_public_error(exc)
                                j.completed_at = datetime.utcnow()
                                j.updated_at = j.completed_at
                                f_db.commit()
                        finally:
                            f_db.close()

                    run_with_sqlite_retry(_finalize_fail, op_name="inline_fail")
                    return

        cls._embedded_executor.submit(worker_runner)
        return job_id

    @classmethod
    def retry_job(cls, job_id: str) -> str:
        """
        Safely creates a new durable retry job from an existing FAILED or CANCELLED durable job,
        preserving the original job failure record for auditability.
        """
        db = SessionLocal()
        try:
            old_job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
            if not old_job:
                raise ValueError(f"Job '{job_id}' not found.")
            if old_job.status not in ("FAILED", "CANCELLED"):
                raise ValueError(f"Only FAILED or CANCELLED jobs can be retried (current status: {old_job.status}).")
            if old_job.execution_mode != "DURABLE_QUEUE" or old_job.payload_json is None:
                raise ValueError("Inline jobs cannot be retried automatically; please re-submit from the analysis view.")
            dataset_id = old_job.dataset_id
            job_type = old_job.job_type
            max_retries = old_job.max_retries if old_job.max_retries is not None else 2
            try:
                payload = json.loads(old_job.payload_json)
            except Exception:
                payload = {}
        finally:
            db.close()

        return cls.submit_task(
            job_type=job_type,
            dataset_id=dataset_id,
            payload=payload,
            max_retries=max_retries,
        )

    @classmethod
    def cancel_job(cls, job_id: str) -> bool:
        """Cooperatively requests cancellation of a queued or running job."""
        def _cancel():
            db = SessionLocal()
            try:
                job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                if not job:
                    return False

                now = datetime.utcnow()
                if job.status == "QUEUED":
                    job.status = "CANCELLED"
                    job.phase = "Cancelled before execution"
                    job.error_message = "Job cancelled by user request."
                    job.cancellation_requested = True
                    job.completed_at = now
                    job.updated_at = now
                    db.commit()
                    return True
                elif job.status == "RUNNING":
                    job.cancellation_requested = True
                    job.phase = "Cancellation requested by user..."
                    job.updated_at = now
                    db.commit()
                    return True
                return False
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()

        return run_with_sqlite_retry(_cancel, op_name="cancel_job")

    @staticmethod
    def _serialize_job(j: ProcessingJob) -> Dict[str, Any]:
        res_dict = None
        if j.result_summary:
            try:
                res_dict = json.loads(j.result_summary)
            except Exception:
                res_dict = {"raw_truncated": True}

        return {
            "job_id": j.id,
            "dataset_id": j.dataset_id,
            "task_type": j.job_type,
            "execution_mode": getattr(j, "execution_mode", "DURABLE_QUEUE"),
            "status": j.status,
            "progress": float(j.progress or 0) / 100.0,
            "phase": j.phase or j.status,
            "worker_id": j.worker_id,
            "retry_count": j.retry_count or 0,
            "max_retries": j.max_retries if j.max_retries is not None else 2,
            "message": j.error_message if j.status in ("FAILED", "CANCELLED") else (j.phase or f"Job is {j.status.lower()}"),
            "result": res_dict,
            "error": j.error_message if j.status in ("FAILED", "CANCELLED") else None,
            "created_at": j.started_at.timestamp() if j.started_at else datetime.utcnow().timestamp(),
            "completed_at": j.completed_at.timestamp() if j.completed_at else None,
        }

    @staticmethod
    def get_job_status(job_id: str) -> Optional[Dict[str, Any]]:
        db = SessionLocal()
        try:
            job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
            if not job:
                return None
            return JobService._serialize_job(job)
        finally:
            db.close()

    @staticmethod
    def list_jobs(dataset_id: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        db = SessionLocal()
        try:
            query = db.query(ProcessingJob)
            if dataset_id:
                query = query.filter(ProcessingJob.dataset_id == dataset_id)
            jobs = query.order_by(ProcessingJob.started_at.desc()).limit(limit).all()
            return [JobService._serialize_job(j) for j in jobs]
        finally:
            db.close()
