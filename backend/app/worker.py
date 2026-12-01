import os
import sys
import json
import time
import uuid
import socket
import signal
import logging
import threading
import traceback
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, Callable

from app.db.session import SessionLocal
from app.db.retry import run_with_sqlite_retry
from app.models.job import ProcessingJob, WorkerHeartbeat
from app.models.dataset import Dataset
from app.schemas.clustering import ClusteringRequest
from app.schemas.anomaly import AnomalyDetectionRequest
from app.schemas.visualization import VisualizationRequest
from app.services.ml_service import MLService
from app.services.dataset_service import DatasetService
from app.services.report_service import ReportService
from app.services.job_service import build_bounded_result_summary, _sanitize_public_error

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
)
logger = logging.getLogger("app.worker")


class JobCancelledException(Exception):
    """Raised when a job has cooperative cancellation requested by a user."""
    pass


class StaleWorkerFencingException(Exception):
    """Raised when a worker attempts to update or finalize a job whose lease/fencing token was claimed by another worker."""
    pass


class _LeaseRenewalThread(threading.Thread):
    """Background daemon thread to continuously renew job lease while execution is active."""

    def __init__(self, worker: "LogClusterWorker", job_id: str, interval: float = 5.0):
        super().__init__(daemon=True, name=f"lease-renewal-{job_id[:8]}")
        self.worker = worker
        self.job_id = job_id
        self.interval = interval
        self.stop_event = threading.Event()

    def run(self):
        while not self.stop_event.is_set():
            if self.stop_event.wait(self.interval):
                break
            if self.worker._stop_event.is_set():
                break
            if self.worker.is_continuous:
                self.worker.register_heartbeat()
            success = self.worker.renew_job_lease(self.job_id)
            if not success:
                logger.warning(f"Lease renewal thread detected lease loss for job {self.job_id}")
                break

    def stop(self):
        self.stop_event.set()


class LogClusterWorker:
    """
    Durable background worker process for LogCluster enterprise tasks.
    Supports atomic database leasing, heartbeats, dead-worker lease recovery,
    fencing tokens for distributed split-brain protection, graceful cooperative shutdown,
    cancellation, and automatic bounded retries.
    """

    def __init__(
        self,
        worker_id: Optional[str] = None,
        poll_interval: float = 1.0,
        lease_duration_sec: int = 60,
        register_signals: bool = True,
    ):
        self.hostname = socket.gethostname()
        self.pid = os.getpid()
        self.worker_id = worker_id or f"worker-{self.hostname}-{self.pid}-{uuid.uuid4().hex[:6]}"
        self.poll_interval = poll_interval
        self.lease_duration_sec = lease_duration_sec
        self._stop_event = threading.Event()
        self._running = False
        self.is_continuous = False
        self.current_job_id: Optional[str] = None
        self.active_fencing_token: Optional[int] = None
        self.lease_lost: bool = False
        if register_signals:
            self._register_signals()

    @property
    def running(self) -> bool:
        return self._running and not self._stop_event.is_set()

    @running.setter
    def running(self, value: bool) -> None:
        self._running = bool(value)
        if value:
            self._stop_event.clear()
        else:
            self._stop_event.set()

    def request_stop(self) -> None:
        """Signals the worker loop to stop cooperatively without acquiring new jobs."""
        self.running = False

    def _register_signals(self):
        try:
            signal.signal(signal.SIGINT, self._handle_shutdown)
            signal.signal(signal.SIGTERM, self._handle_shutdown)
        except Exception:
            pass  # Signals can only be registered in the main interpreter thread

    def _handle_shutdown(self, signum, frame):
        logger.info(f"Worker {self.worker_id} received shutdown signal ({signum}). Initiating graceful termination...")
        self.request_stop()

    def register_heartbeat(self, status_override: Optional[str] = None) -> bool:
        """Records continuous worker liveness in worker_heartbeats table."""
        def _hb():
            db = SessionLocal()
            try:
                hb = db.query(WorkerHeartbeat).filter(WorkerHeartbeat.worker_id == self.worker_id).first()
                now = datetime.utcnow()
                target_status = status_override or ("ACTIVE" if self.running else "STOPPED")
                if not hb:
                    hb = WorkerHeartbeat(
                        worker_id=self.worker_id,
                        hostname=self.hostname,
                        pid=self.pid,
                        last_heartbeat=now,
                        status=target_status,
                        started_at=now,
                    )
                    db.add(hb)
                else:
                    hb.last_heartbeat = now
                    hb.hostname = self.hostname
                    hb.pid = self.pid
                    hb.status = target_status
                db.commit()
                return True
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()

        try:
            return run_with_sqlite_retry(_hb, max_attempts=3, op_name="worker_heartbeat")
        except Exception as e:
            logger.warning(f"Failed to record worker heartbeat: {e}")
            return False

    def renew_job_lease(self, job_id: str) -> bool:
        """
        Extends lease timeout on currently active job asserting fencing token.
        Does not falsely mark lease_lost on transient SQLite lock contention.
        """
        def _renew():
            db = SessionLocal()
            try:
                query = db.query(ProcessingJob).filter(
                    ProcessingJob.id == job_id,
                    ProcessingJob.worker_id == self.worker_id,
                    ProcessingJob.status == "RUNNING",
                )
                if self.active_fencing_token is not None:
                    query = query.filter(ProcessingJob.fencing_token == self.active_fencing_token)

                now = datetime.utcnow()
                rows_updated = query.update({
                    ProcessingJob.lease_timeout: now + timedelta(seconds=self.lease_duration_sec),
                    ProcessingJob.updated_at: now,
                })
                db.commit()
                return rows_updated
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()

        try:
            rows_updated = run_with_sqlite_retry(_renew, max_attempts=4, op_name=f"renew_lease_{job_id[:8]}")
            if rows_updated == 0:
                logger.warning(
                    f"Worker {self.worker_id} lost lease for job {job_id} (fencing_token={self.active_fencing_token})"
                )
                self.lease_lost = True
                return False
            return True
        except Exception as e:
            logger.warning(f"Transient failure renewing lease for job {job_id}: {e}")
            return True  # Do not kill a healthy computation over a temporary lock; fencing check at commit guards correctness

    def recover_expired_leases(self):
        """Finds active jobs whose worker lease expired, and safely requeues or fails them with fencing token bump."""
        def _recover():
            db = SessionLocal()
            try:
                now = datetime.utcnow()
                expired_jobs = db.query(ProcessingJob).filter(
                    ProcessingJob.status == "RUNNING",
                    ProcessingJob.lease_timeout.isnot(None),
                    ProcessingJob.lease_timeout < now,
                ).all()

                for job in expired_jobs:
                    job.fencing_token = (job.fencing_token or 0) + 1
                    job.updated_at = now
                    if (job.retry_count or 0) < (job.max_retries or 0):
                        job.retry_count = (job.retry_count or 0) + 1
                        job.status = "QUEUED"
                        job.worker_id = None
                        job.lease_timeout = None
                        job.phase = f"Requeued after worker lease timeout (attempt {job.retry_count}/{job.max_retries})"
                        logger.warning(
                            f"Requeued job {job.id} ({job.job_type}) after lease expired. "
                            f"Fencing token bumped to {job.fencing_token}. Attempt {job.retry_count}/{job.max_retries}"
                        )
                    else:
                        job.status = "FAILED"
                        job.error_message = (
                            f"Job lease expired (worker {job.worker_id}) and exceeded maximum retries ({job.max_retries})."
                        )
                        job.lease_timeout = None
                        job.completed_at = now
                        logger.error(
                            f"Marked job {job.id} FAILED after exceeding retries on lease timeout. "
                            f"Fencing token bumped to {job.fencing_token}."
                        )
                if expired_jobs:
                    db.commit()
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()

        try:
            run_with_sqlite_retry(_recover, max_attempts=3, op_name="recover_expired_leases")
        except Exception as e:
            logger.error(f"Error recovering expired leases: {e}")

    def acquire_next_job(self) -> Optional[ProcessingJob]:
        """Atomically leases the oldest QUEUED durable job and increments the fencing token."""
        if self._stop_event.is_set():
            return None

        def _acq():
            db = SessionLocal()
            try:
                now = datetime.utcnow()
                job = db.query(ProcessingJob).filter(
                    ProcessingJob.status == "QUEUED",
                    ProcessingJob.execution_mode == "DURABLE_QUEUE",
                    ProcessingJob.cancellation_requested == False,
                ).order_by(ProcessingJob.started_at.asc()).first()

                if not job:
                    return None

                new_token = (job.fencing_token or 0) + 1
                lease_expires = now + timedelta(seconds=self.lease_duration_sec)
                rows_updated = db.query(ProcessingJob).filter(
                    ProcessingJob.id == job.id,
                    ProcessingJob.status == "QUEUED",
                    ProcessingJob.execution_mode == "DURABLE_QUEUE",
                    ProcessingJob.cancellation_requested == False,
                ).update({
                    ProcessingJob.status: "RUNNING",
                    ProcessingJob.worker_id: self.worker_id,
                    ProcessingJob.fencing_token: new_token,
                    ProcessingJob.lease_timeout: lease_expires,
                    ProcessingJob.phase: "Job acquired by worker",
                    ProcessingJob.updated_at: now,
                })
                db.commit()

                if rows_updated == 1:
                    self.active_fencing_token = new_token
                    self.lease_lost = False
                    db.refresh(job)
                    logger.info(
                        f"Worker {self.worker_id} acquired job {job.id} ({job.job_type}) "
                        f"with fencing_token={new_token} for dataset '{job.dataset_id}'"
                    )
                    return job
                return None
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()

        try:
            return run_with_sqlite_retry(_acq, max_attempts=3, op_name="acquire_next_job")
        except Exception as e:
            logger.error(f"Error acquiring job: {e}")
            return None

    def acquire_specific_job(self, job_id: str) -> Optional[ProcessingJob]:
        """Atomically leases a specific QUEUED job by ID (used for embedded one-shot dispatch)."""
        def _acq_specific():
            db = SessionLocal()
            try:
                now = datetime.utcnow()
                job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                if not job or job.status != "QUEUED" or job.cancellation_requested:
                    return None

                new_token = (job.fencing_token or 0) + 1
                lease_expires = now + timedelta(seconds=self.lease_duration_sec)
                rows_updated = db.query(ProcessingJob).filter(
                    ProcessingJob.id == job_id,
                    ProcessingJob.status == "QUEUED",
                    ProcessingJob.cancellation_requested == False,
                ).update({
                    ProcessingJob.status: "RUNNING",
                    ProcessingJob.worker_id: self.worker_id,
                    ProcessingJob.fencing_token: new_token,
                    ProcessingJob.lease_timeout: lease_expires,
                    ProcessingJob.phase: "Job acquired by worker",
                    ProcessingJob.updated_at: now,
                })
                db.commit()

                if rows_updated == 1:
                    self.active_fencing_token = new_token
                    self.lease_lost = False
                    db.refresh(job)
                    return job
                return None
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()

        try:
            return run_with_sqlite_retry(_acq_specific, max_attempts=3, op_name=f"acquire_specific_{job_id[:8]}")
        except Exception as e:
            logger.error(f"Error acquiring specific job {job_id}: {e}")
            return None

    def execute_job(self, job_id: str):
        """Executes a leased job with fencing token validation, lease renewal, and cooperative cancellation."""
        self.current_job_id = job_id
        self.lease_lost = False
        db = SessionLocal()
        renewal_thread = None
        try:
            job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
            if not job or job.status != "RUNNING":
                return

            if self.active_fencing_token is None:
                self.active_fencing_token = job.fencing_token

            dataset_id = job.dataset_id
            job_type = job.job_type.upper()
            payload = {}
            if job.payload_json:
                try:
                    payload = json.loads(job.payload_json)
                except Exception:
                    payload = {}
            # Release initial read transaction before ML execution starts
            db.rollback()

            # Start background lease renewal thread
            renewal_interval = max(2.0, min(10.0, self.lease_duration_sec / 3.0))
            renewal_thread = _LeaseRenewalThread(self, job_id, interval=renewal_interval)
            renewal_thread.start()

            def progress_callback(percent: int, phase_description: str = ""):
                if self.lease_lost:
                    raise StaleWorkerFencingException(
                        f"Worker {self.worker_id} lease lost for job {job_id} (fencing token bumped)."
                    )

                def _prog():
                    w_db = SessionLocal()
                    try:
                        current_job = w_db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                        if not current_job or current_job.cancellation_requested or current_job.status == "CANCELLED":
                            raise JobCancelledException(f"Job {job_id} was cancelled by user request.")

                        if current_job.fencing_token != self.active_fencing_token:
                            self.lease_lost = True
                            raise StaleWorkerFencingException(
                                f"Job {job_id} fencing token mismatch ({current_job.fencing_token} != {self.active_fencing_token}). Stale worker."
                            )

                        now = datetime.utcnow()
                        current_job.progress = min(max(int(percent), 0), 99)
                        if phase_description:
                            current_job.phase = phase_description[:100]
                        current_job.lease_timeout = now + timedelta(seconds=self.lease_duration_sec)
                        current_job.updated_at = now
                        w_db.commit()
                    except (JobCancelledException, StaleWorkerFencingException):
                        w_db.rollback()
                        raise
                    except Exception:
                        w_db.rollback()
                        raise
                    finally:
                        w_db.close()

                run_with_sqlite_retry(_prog, max_attempts=4, op_name=f"progress_{job_id[:8]}")

            logger.info(
                f"Executing {job_type} job {job_id} on dataset '{dataset_id}' "
                f"with fencing_token={self.active_fencing_token}..."
            )
            result = self._dispatch_task(job_type, dataset_id, payload, progress_callback)

            if self.lease_lost:
                raise StaleWorkerFencingException(
                    f"Worker {self.worker_id} finished computation but lease was lost. Refusing to publish stale result."
                )

            summary_str = build_bounded_result_summary(result)

            def _commit_completed():
                f_db = SessionLocal()
                try:
                    now = datetime.utcnow()
                    rows_updated = f_db.query(ProcessingJob).filter(
                        ProcessingJob.id == job_id,
                        ProcessingJob.worker_id == self.worker_id,
                        ProcessingJob.fencing_token == self.active_fencing_token,
                        ProcessingJob.status == "RUNNING",
                    ).update({
                        ProcessingJob.status: "COMPLETED",
                        ProcessingJob.progress: 100,
                        ProcessingJob.phase: "Execution completed successfully",
                        ProcessingJob.completed_at: now,
                        ProcessingJob.updated_at: now,
                        ProcessingJob.error_message: None,
                        ProcessingJob.error_traceback: None,
                        ProcessingJob.lease_timeout: None,
                        ProcessingJob.result_summary: summary_str,
                    })
                    f_db.commit()
                    return rows_updated
                except Exception:
                    f_db.rollback()
                    raise
                finally:
                    f_db.close()

            rows_updated = run_with_sqlite_retry(_commit_completed, max_attempts=5, op_name=f"complete_{job_id[:8]}")
            if rows_updated == 0:
                raise StaleWorkerFencingException(
                    f"Worker {self.worker_id} could not commit COMPLETED for job {job_id}: lease lost or fencing token changed."
                )

            logger.info(f"Successfully completed {job_type} job {job_id} (fencing_token={self.active_fencing_token}).")

        except JobCancelledException as e:
            logger.warning(f"Job {job_id} cancelled during execution: {e}")

            def _mark_cancelled():
                c_db = SessionLocal()
                try:
                    job_row = c_db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                    if job_row and job_row.fencing_token == self.active_fencing_token:
                        now = datetime.utcnow()
                        job_row.status = "CANCELLED"
                        job_row.phase = "Cancelled"
                        job_row.error_message = "Job execution cancelled by user request."
                        job_row.completed_at = now
                        job_row.updated_at = now
                        job_row.lease_timeout = None
                        c_db.commit()
                except Exception:
                    c_db.rollback()
                    raise
                finally:
                    c_db.close()

            run_with_sqlite_retry(_mark_cancelled, max_attempts=4, op_name=f"cancel_{job_id[:8]}")

        except StaleWorkerFencingException as e:
            logger.error(f"STALE WORKER DETECTED for job {job_id}: {e}. Discarding write to preserve consistency.")

        except Exception as e:
            tb = traceback.format_exc()
            logger.error(f"Execution failed for job {job_id}: {e}\n{tb}")
            public_msg = _sanitize_public_error(e)

            def _mark_failed_or_retry():
                e_db = SessionLocal()
                try:
                    job_row = e_db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                    if job_row and job_row.fencing_token == self.active_fencing_token:
                        now = datetime.utcnow()
                        if (job_row.retry_count or 0) < (job_row.max_retries or 0) and self._is_retryable(e):
                            job_row.retry_count = (job_row.retry_count or 0) + 1
                            job_row.status = "QUEUED"
                            job_row.worker_id = None
                            job_row.lease_timeout = None
                            job_row.fencing_token = (job_row.fencing_token or 0) + 1
                            job_row.phase = f"Retrying task after error (attempt {job_row.retry_count}/{job_row.max_retries})"
                            job_row.error_message = public_msg
                            job_row.error_traceback = tb
                            job_row.updated_at = now
                            logger.info(f"Scheduled retry for job {job_id} ({job_row.retry_count}/{job_row.max_retries})")
                        else:
                            job_row.status = "FAILED"
                            job_row.phase = "Failed"
                            job_row.error_message = public_msg
                            job_row.error_traceback = tb
                            job_row.completed_at = now
                            job_row.updated_at = now
                            job_row.lease_timeout = None
                        e_db.commit()
                    elif job_row:
                        logger.error(f"Failed job {job_id} had fencing token mismatch; ignoring failure write.")
                except Exception:
                    e_db.rollback()
                    raise
                finally:
                    e_db.close()

            run_with_sqlite_retry(_mark_failed_or_retry, max_attempts=4, op_name=f"fail_{job_id[:8]}")

        finally:
            if renewal_thread:
                renewal_thread.stop()
                renewal_thread.join(timeout=3.0)
            self.current_job_id = None
            self.active_fencing_token = None
            self.lease_lost = False
            db.close()

    def _dispatch_task(self, job_type: str, dataset_id: str, payload: dict, progress_callback: Callable):
        db = SessionLocal()
        try:
            if job_type == "CLUSTERING":
                req = ClusteringRequest(**payload)
                return MLService.run_clustering(db, dataset_id, req, progress_callback=progress_callback)

            elif job_type in ("ANOMALY_DETECTION", "ANOMALY"):
                req = AnomalyDetectionRequest(**payload)
                return MLService.run_anomaly_detection(db, dataset_id, req, progress_callback=progress_callback)

            elif job_type in ("VISUALIZATION", "REDUCTION"):
                req = VisualizationRequest(**payload)
                return MLService.run_visualization(db, dataset_id, req, progress_callback=progress_callback)

            elif job_type in ("DATASET_INGESTION", "INGESTION"):
                ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
                if not ds:
                    raise ValueError(f"Dataset {dataset_id} not found")
                batch_size = payload.get("batch_size", 500)
                return DatasetService.ingest_file(db, ds, batch_size=batch_size, progress_callback=progress_callback)

            elif job_type in ("REPORT_GENERATION", "REPORT"):
                if progress_callback:
                    progress_callback(25, "Compiling dataset analytics and ML summaries")
                report = ReportService.generate_json_report(db, dataset_id)
                if progress_callback:
                    progress_callback(85, "Finalizing report output")
                return report

            else:
                raise ValueError(f"Unknown background task type: {job_type}")
        finally:
            db.close()

    def _is_retryable(self, exc: Exception) -> bool:
        """Determines if a failure is transient and safe to retry automatically."""
        if isinstance(exc, (ValueError, KeyError, TypeError, json.JSONDecodeError)):
            return False
        return True

    def run_loop(self):
        """Main execution loop for dedicated or hosted continuous worker daemon."""
        self.running = True
        self.is_continuous = True
        logger.info(f"LogCluster Worker {self.worker_id} started on {self.hostname} (PID: {self.pid}). Listening for jobs...")

        last_heartbeat_time = 0.0
        last_recovery_time = 0.0

        try:
            while self.running:
                current_time = time.time()

                # 1. Heartbeat every 5 seconds
                if current_time - last_heartbeat_time >= 5.0:
                    self.register_heartbeat()
                    last_heartbeat_time = current_time

                # 2. Recover dead worker leases every 15 seconds
                if current_time - last_recovery_time >= 15.0:
                    self.recover_expired_leases()
                    last_recovery_time = current_time

                if not self.running:
                    break

                # 3. Acquire and execute next queued durable job
                job = self.acquire_next_job()
                if job:
                    self.execute_job(job.id)
                else:
                    self._stop_event.wait(self.poll_interval)
        finally:
            self._running = False
            self._stop_event.set()
            self.is_continuous = False
            self.register_heartbeat(status_override="STOPPED")
            logger.info(f"Worker {self.worker_id} stopped cleanly.")

    def run_single_job(self, job_id: str):
        """Executes a single specific job atomically (one-shot fallback; does not register a continuous heartbeat)."""
        if self.acquire_specific_job(job_id):
            self.execute_job(job_id)


def main():
    worker = LogClusterWorker(register_signals=True)
    worker.run_loop()


if __name__ == "__main__":
    main()
