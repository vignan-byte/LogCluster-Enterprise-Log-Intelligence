import uuid
import json
import logging
import threading
from datetime import datetime, timedelta
from typing import Callable, Any, Optional, Dict, List, Set, Tuple
from concurrent.futures import ThreadPoolExecutor

from app.db.session import SessionLocal
from app.models.job import ProcessingJob, WorkerHeartbeat

logger = logging.getLogger("app.services.job_service")

class JobConflictError(Exception):
    """Raised when a conflicting job is already executing for the same dataset and task."""
    pass

class JobCancelledError(Exception):
    """Raised when a job has been cancelled by user request."""
    pass

class JobService:
    _embedded_executor = ThreadPoolExecutor(max_workers=3)
    _active_lock = threading.Lock()
    _active_tasks: Dict[Tuple[str, str], str] = {}  # (dataset_id, job_type) -> job_id

    @classmethod
    def is_worker_active(cls) -> bool:
        """Checks if a dedicated background worker process has sent a heartbeat recently."""
        db = SessionLocal()
        try:
            threshold = datetime.utcnow() - timedelta(seconds=15)
            active_worker = db.query(WorkerHeartbeat).filter(
                WorkerHeartbeat.status == "ACTIVE",
                WorkerHeartbeat.last_heartbeat >= threshold
            ).first()
            return active_worker is not None
        except Exception:
            return False
        finally:
            db.close()

    @classmethod
    def check_conflict(cls, dataset_id: str, job_type: str) -> None:
        """
        Ensures no concurrent duplicate execution for the same (dataset_id, job_type).
        Checks active records in the database.
        """
        target_ds = dataset_id or "system"
        with cls._active_lock:
            existing = cls._active_tasks.get((target_ds, job_type))
            if existing:
                raise JobConflictError(
                    f"A {job_type} job ({existing}) is currently in progress for dataset '{target_ds}'."
                )

        db = SessionLocal()
        try:
            active_db_job = db.query(ProcessingJob).filter(
                ProcessingJob.dataset_id == target_ds,
                ProcessingJob.job_type == job_type,
                ProcessingJob.status.in_(["QUEUED", "RUNNING"])
            ).first()
            if active_db_job:
                with cls._active_lock:
                    cls._active_tasks[(target_ds, job_type)] = active_db_job.id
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
        max_retries: int = 2
    ) -> str:
        """
        Submits a durable background task. If no dedicated worker is running,
        seamlessly dispatches to the embedded worker engine.
        """
        target_ds = dataset_id or "system"
        cls.check_conflict(target_ds, job_type)

        job_id = str(uuid.uuid4())
        payload_str = json.dumps(payload or {})

        db = SessionLocal()
        try:
            job = ProcessingJob(
                id=job_id,
                dataset_id=target_ds,
                job_type=job_type,
                status="QUEUED",
                progress=0,
                phase="Queued in job queue",
                payload_json=payload_str,
                max_retries=max_retries,
                retry_count=0,
                started_at=datetime.utcnow()
            )
            db.add(job)
            db.commit()

            with cls._active_lock:
                cls._active_tasks[(target_ds, job_type)] = job_id
        finally:
            db.close()

        # If dedicated worker process is NOT active, dispatch to embedded worker runner
        if not cls.is_worker_active():
            def run_embedded():
                from app.worker import LogClusterWorker
                try:
                    worker = LogClusterWorker(worker_id="embedded-worker")
                    worker.run_single_job(job_id)
                finally:
                    with cls._active_lock:
                        cls._active_tasks.pop((target_ds, job_type), None)

            cls._embedded_executor.submit(run_embedded)

        return job_id

    @classmethod
    def submit_job(
        cls,
        target_func: Callable[..., Any],
        job_type: str = "COMPUTE",
        *args: Any,
        dataset_id: Optional[str] = None,
        **kwargs: Any
    ) -> str:
        """
        Legacy/Direct callable dispatch supporting embedded progress reporting.
        """
        target_ds = dataset_id or "system"
        cls.check_conflict(target_ds, job_type)

        job_id = str(uuid.uuid4())
        db = SessionLocal()
        try:
            job = ProcessingJob(
                id=job_id,
                dataset_id=target_ds,
                job_type=job_type,
                status="QUEUED",
                progress=0,
                phase="Queued in memory worker",
                started_at=datetime.utcnow()
            )
            db.add(job)
            db.commit()

            with cls._active_lock:
                cls._active_tasks[(target_ds, job_type)] = job_id
        finally:
            db.close()

        def worker_runner():
            w_db = SessionLocal()
            try:
                j = w_db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                if not j:
                    return
                j.status = "RUNNING"
                j.progress = 5
                j.phase = "Executing workload"
                w_db.commit()

                def progress_cb(pct: int, phase_txt: str = ""):
                    p_db = SessionLocal()
                    try:
                        p_job = p_db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                        if p_job and (p_job.cancellation_requested or p_job.status == "CANCELLED"):
                            raise JobCancelledError("Job was cancelled by user.")
                        if p_job:
                            p_job.progress = min(max(pct, 0), 99)
                            if phase_txt:
                                p_job.phase = phase_txt
                            p_db.commit()
                    finally:
                        p_db.close()

                import inspect
                sig = inspect.signature(target_func)
                if "progress_callback" in sig.parameters:
                    kwargs["progress_callback"] = progress_cb

                res = target_func(*args, **kwargs)

                j = w_db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                if j:
                    j.status = "COMPLETED"
                    j.progress = 100
                    j.phase = "Completed successfully"
                    j.completed_at = datetime.utcnow()
                    summary = res.model_dump() if hasattr(res, "model_dump") else res
                    if summary:
                        j.result_summary = json.dumps(summary, default=str)[:8000]
                    w_db.commit()
            except JobCancelledError:
                w_db.rollback()
                j = w_db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                if j:
                    j.status = "CANCELLED"
                    j.phase = "Cancelled"
                    j.error_message = "Job cancelled by user request."
                    j.completed_at = datetime.utcnow()
                    w_db.commit()
            except Exception as e:
                w_db.rollback()
                j = w_db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                if j:
                    j.status = "FAILED"
                    j.phase = "Failed"
                    j.error_message = str(e)
                    j.completed_at = datetime.utcnow()
                    w_db.commit()
            finally:
                with cls._active_lock:
                    cls._active_tasks.pop((target_ds, job_type), None)
                w_db.close()

        cls._embedded_executor.submit(worker_runner)
        return job_id

    @classmethod
    def cancel_job(cls, job_id: str) -> bool:
        """Cooperatively requests cancellation of a queued or running job."""
        db = SessionLocal()
        try:
            job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
            if not job:
                return False

            if job.status == "QUEUED":
                job.status = "CANCELLED"
                job.phase = "Cancelled before execution"
                job.cancellation_requested = True
                job.completed_at = datetime.utcnow()
                db.commit()
                with cls._active_lock:
                    cls._active_tasks.pop((job.dataset_id, job.job_type), None)
                return True
            elif job.status == "RUNNING":
                job.cancellation_requested = True
                job.phase = "Cancellation requested by user..."
                db.commit()
                return True
            return False
        finally:
            db.close()

    @staticmethod
    def get_job_status(job_id: str) -> Optional[Dict[str, Any]]:
        db = SessionLocal()
        try:
            job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
            if not job:
                return None

            result_dict = None
            if job.result_summary:
                try:
                    result_dict = json.loads(job.result_summary)
                except Exception:
                    result_dict = {"raw": job.result_summary}

            return {
                "job_id": job.id,
                "dataset_id": job.dataset_id,
                "task_type": job.job_type,
                "status": job.status,
                "progress": float(job.progress or 0) / 100.0,
                "phase": job.phase or job.status,
                "worker_id": job.worker_id,
                "retry_count": job.retry_count,
                "max_retries": job.max_retries,
                "message": job.error_message if job.status in ("FAILED", "CANCELLED") else (job.phase or f"Job is {job.status.lower()}"),
                "result": result_dict,
                "error": job.error_message if job.status in ("FAILED", "CANCELLED") else None,
                "error_traceback": job.error_traceback if job.status == "FAILED" else None,
                "created_at": job.started_at.timestamp() if job.started_at else datetime.utcnow().timestamp(),
                "completed_at": job.completed_at.timestamp() if job.completed_at else None
            }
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

            results = []
            for j in jobs:
                res_dict = None
                if j.result_summary:
                    try:
                        res_dict = json.loads(j.result_summary)
                    except Exception:
                        pass
                results.append({
                    "job_id": j.id,
                    "dataset_id": j.dataset_id,
                    "task_type": j.job_type,
                    "status": j.status,
                    "progress": float(j.progress or 0) / 100.0,
                    "phase": j.phase or j.status,
                    "worker_id": j.worker_id,
                    "retry_count": j.retry_count,
                    "max_retries": j.max_retries,
                    "message": j.error_message if j.status in ("FAILED", "CANCELLED") else (j.phase or f"Job is {j.status.lower()}"),
                    "result": res_dict,
                    "error": j.error_message if j.status in ("FAILED", "CANCELLED") else None,
                    "error_traceback": j.error_traceback if j.status == "FAILED" else None,
                    "created_at": j.started_at.timestamp() if j.started_at else datetime.utcnow().timestamp(),
                    "completed_at": j.completed_at.timestamp() if j.completed_at else None
                })
            return results
        finally:
            db.close()
