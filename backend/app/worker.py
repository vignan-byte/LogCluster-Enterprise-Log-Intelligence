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
from app.models.job import ProcessingJob, WorkerHeartbeat
from app.models.dataset import Dataset
from app.schemas.clustering import ClusteringRequest
from app.schemas.anomaly import AnomalyDetectionRequest
from app.schemas.visualization import VisualizationRequest
from app.services.ml_service import MLService
from app.services.dataset_service import DatasetService
from app.services.report_service import ReportService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s"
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
    def __init__(self, worker: 'LogClusterWorker', job_id: str, interval: float = 5.0):
        super().__init__(daemon=True)
        self.worker = worker
        self.job_id = job_id
        self.interval = interval
        self.stop_event = threading.Event()

    def run(self):
        while not self.stop_event.is_set():
            if self.stop_event.wait(self.interval):
                break
            if not self.worker.running and self.stop_event.is_set():
                break
            if self.worker.running:
                self.worker.register_heartbeat()
            success = self.worker.renew_job_lease(self.job_id)
            if not success:
                logger.warning(f"Lease renewal thread detected lease loss for job {self.job_id}")
                break

    def stop(self):
        self.stop_event.set()

class LogClusterWorker:
    """
    Dedicated, durable background worker process for LogCluster enterprise tasks.
    Supports atomic database leasing, heartbeats, dead-worker lease recovery,
    fencing tokens for distributed split-brain protection, graceful shutdown,
    cooperative cancellation, and automatic retries.
    """
    def __init__(self, worker_id: Optional[str] = None, poll_interval: float = 1.0, lease_duration_sec: int = 60):
        self.hostname = socket.gethostname()
        self.pid = os.getpid()
        self.worker_id = worker_id or f"worker-{self.hostname}-{self.pid}-{uuid.uuid4().hex[:6]}"
        self.poll_interval = poll_interval
        self.lease_duration_sec = lease_duration_sec
        self.running = False
        self.current_job_id: Optional[str] = None
        self.active_fencing_token: Optional[int] = None
        self.lease_lost: bool = False
        self._register_signals()

    def _register_signals(self):
        try:
            signal.signal(signal.SIGINT, self._handle_shutdown)
            signal.signal(signal.SIGTERM, self._handle_shutdown)
        except Exception:
            pass  # On Windows, some signals may be limited in secondary threads

    def _handle_shutdown(self, signum, frame):
        logger.info(f"Worker {self.worker_id} received shutdown signal ({signum}). Initiating graceful termination...")
        self.running = False

    def register_heartbeat(self):
        """Records worker liveness in worker_heartbeats table."""
        db = SessionLocal()
        try:
            hb = db.query(WorkerHeartbeat).filter(WorkerHeartbeat.worker_id == self.worker_id).first()
            now = datetime.utcnow()
            if not hb:
                hb = WorkerHeartbeat(
                    worker_id=self.worker_id,
                    hostname=self.hostname,
                    pid=self.pid,
                    last_heartbeat=now,
                    status="ACTIVE",
                    started_at=now
                )
                db.add(hb)
            else:
                hb.last_heartbeat = now
                hb.hostname = self.hostname
                hb.pid = self.pid
                hb.status = "ACTIVE" if self.running else "SHUTTING_DOWN"
            db.commit()
        except Exception as e:
            logger.warning(f"Failed to record worker heartbeat: {e}")
            db.rollback()
        finally:
            db.close()

    def renew_job_lease(self, job_id: str) -> bool:
        """Extends lease timeout on currently active job asserting fencing token to prevent premature reclamation."""
        db = SessionLocal()
        try:
            query = db.query(ProcessingJob).filter(
                ProcessingJob.id == job_id,
                ProcessingJob.worker_id == self.worker_id,
                ProcessingJob.status == "RUNNING"
            )
            if self.active_fencing_token is not None:
                query = query.filter(ProcessingJob.fencing_token == self.active_fencing_token)

            now = datetime.utcnow()
            rows_updated = query.update({
                ProcessingJob.lease_timeout: now + timedelta(seconds=self.lease_duration_sec)
            })
            db.commit()
            if rows_updated == 0:
                logger.warning(f"Worker {self.worker_id} lost lease for job {job_id} (fencing_token={self.active_fencing_token})")
                self.lease_lost = True
                return False
            return True
        except Exception as e:
            logger.warning(f"Failed to renew lease for job {job_id}: {e}")
            db.rollback()
            return False
        finally:
            db.close()

    def recover_expired_leases(self):
        """Finds active jobs whose worker lease expired, and safely requeues or fails them with fencing token bump."""
        db = SessionLocal()
        try:
            now = datetime.utcnow()
            expired_jobs = db.query(ProcessingJob).filter(
                ProcessingJob.status == "RUNNING",
                ProcessingJob.lease_timeout.isnot(None),
                ProcessingJob.lease_timeout < now
            ).all()

            for job in expired_jobs:
                job.fencing_token = (job.fencing_token or 0) + 1
                if job.retry_count < job.max_retries:
                    job.retry_count += 1
                    job.status = "QUEUED"
                    job.worker_id = None
                    job.lease_timeout = None
                    job.phase = f"Requeued after worker lease timeout (attempt {job.retry_count}/{job.max_retries})"
                    logger.warning(f"Requeued job {job.id} ({job.job_type}) after lease expired. Fencing token bumped to {job.fencing_token}. Attempt {job.retry_count}/{job.max_retries}")
                else:
                    job.status = "FAILED"
                    job.error_message = f"Job lease expired (worker {job.worker_id}) and exceeded maximum retries ({job.max_retries})."
                    job.completed_at = now
                    logger.error(f"Marked job {job.id} FAILED after exceeding retries on lease timeout. Fencing token bumped to {job.fencing_token}.")
            if expired_jobs:
                db.commit()
        except Exception as e:
            logger.error(f"Error recovering expired leases: {e}")
            db.rollback()
        finally:
            db.close()

    def acquire_next_job(self) -> Optional[ProcessingJob]:
        """Atomically leases the oldest QUEUED job and increments the fencing token."""
        db = SessionLocal()
        try:
            now = datetime.utcnow()
            # Select oldest queued job
            job = db.query(ProcessingJob).filter(
                ProcessingJob.status == "QUEUED"
            ).order_by(ProcessingJob.started_at.asc()).first()

            if not job:
                return None

            new_token = (job.fencing_token or 0) + 1
            lease_expires = now + timedelta(seconds=self.lease_duration_sec)
            rows_updated = db.query(ProcessingJob).filter(
                ProcessingJob.id == job.id,
                ProcessingJob.status == "QUEUED"
            ).update({
                ProcessingJob.status: "RUNNING",
                ProcessingJob.worker_id: self.worker_id,
                ProcessingJob.fencing_token: new_token,
                ProcessingJob.lease_timeout: lease_expires,
                ProcessingJob.phase: "Job acquired by worker"
            })
            db.commit()

            if rows_updated == 1:
                self.active_fencing_token = new_token
                self.lease_lost = False
                db.refresh(job)
                logger.info(f"Worker {self.worker_id} acquired job {job.id} ({job.job_type}) with fencing_token={new_token} for dataset '{job.dataset_id}'")
                return job
            return None
        except Exception as e:
            logger.error(f"Error acquiring job: {e}")
            db.rollback()
            return None
        finally:
            db.close()

    def acquire_specific_job(self, job_id: str) -> Optional[ProcessingJob]:
        """Atomically leases a specific job by ID (used for embedded/direct dispatch)."""
        db = SessionLocal()
        try:
            now = datetime.utcnow()
            job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
            if not job or job.status != "QUEUED":
                return None

            new_token = (job.fencing_token or 0) + 1
            lease_expires = now + timedelta(seconds=self.lease_duration_sec)
            rows_updated = db.query(ProcessingJob).filter(
                ProcessingJob.id == job_id,
                ProcessingJob.status == "QUEUED"
            ).update({
                ProcessingJob.status: "RUNNING",
                ProcessingJob.worker_id: self.worker_id,
                ProcessingJob.fencing_token: new_token,
                ProcessingJob.lease_timeout: lease_expires,
                ProcessingJob.phase: "Job acquired by worker"
            })
            db.commit()

            if rows_updated == 1:
                self.active_fencing_token = new_token
                self.lease_lost = False
                db.refresh(job)
                return job
            return None
        except Exception as e:
            logger.error(f"Error acquiring specific job {job_id}: {e}")
            db.rollback()
            return None
        finally:
            db.close()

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

            # Start background lease renewal
            renewal_interval = max(2.0, min(10.0, self.lease_duration_sec / 3.0))
            renewal_thread = _LeaseRenewalThread(self, job_id, interval=renewal_interval)
            renewal_thread.start()

            # Progress callback for the workload
            def progress_callback(percent: int, phase_description: str = ""):
                if self.lease_lost:
                    raise StaleWorkerFencingException(
                        f"Worker {self.worker_id} lease lost for job {job_id} (fencing token bumped)."
                    )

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

                    current_job.progress = min(max(int(percent), 0), 99)
                    if phase_description:
                        current_job.phase = phase_description
                    current_job.lease_timeout = datetime.utcnow() + timedelta(seconds=self.lease_duration_sec)
                    w_db.commit()
                finally:
                    w_db.close()

            logger.info(f"Executing {job_type} job {job_id} on dataset '{dataset_id}' with fencing_token={self.active_fencing_token}...")
            result = self._dispatch_task(job_type, dataset_id, payload, progress_callback)

            if self.lease_lost:
                raise StaleWorkerFencingException(
                    f"Worker {self.worker_id} finished computation but lease was lost. Refusing to publish stale result."
                )

            # Build result summary
            summary = None
            if hasattr(result, "model_dump"):
                summary = result.model_dump()
            elif isinstance(result, dict):
                summary = result
            elif isinstance(result, (list, str, int, float, bool)):
                summary = {"output": result}

            summary_str = None
            if summary is not None:
                try:
                    summary_str = json.dumps(summary, default=str)[:8000]
                except Exception:
                    summary_str = str(summary)[:8000]

            # Mark completed atomically with fencing token assertion
            now = datetime.utcnow()
            rows_updated = db.query(ProcessingJob).filter(
                ProcessingJob.id == job_id,
                ProcessingJob.worker_id == self.worker_id,
                ProcessingJob.fencing_token == self.active_fencing_token,
                ProcessingJob.status == "RUNNING"
            ).update({
                ProcessingJob.status: "COMPLETED",
                ProcessingJob.progress: 100,
                ProcessingJob.phase: "Execution completed successfully",
                ProcessingJob.completed_at: now,
                ProcessingJob.error_message: None,
                ProcessingJob.error_traceback: None,
                ProcessingJob.lease_timeout: None,
                ProcessingJob.result_summary: summary_str
            })
            db.commit()

            if rows_updated == 0:
                raise StaleWorkerFencingException(
                    f"Worker {self.worker_id} could not commit COMPLETED for job {job_id}: lease lost or fencing token changed."
                )

            logger.info(f"Successfully completed {job_type} job {job_id} (fencing_token={self.active_fencing_token}).")

        except JobCancelledException as e:
            db.rollback()
            logger.warning(f"Job {job_id} cancelled during execution: {e}")
            job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
            if job:
                job.status = "CANCELLED"
                job.phase = "Cancelled"
                job.error_message = "Job execution cancelled by user request."
                job.completed_at = datetime.utcnow()
                job.lease_timeout = None
                db.commit()

        except StaleWorkerFencingException as e:
            db.rollback()
            logger.error(f"STALE WORKER DETECTED for job {job_id}: {e}. Discarding write to preserve distributed consistency.")

        except Exception as e:
            db.rollback()
            tb = traceback.format_exc()
            logger.error(f"Execution failed for job {job_id}: {e}\n{tb}")
            job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
            if job and job.fencing_token == self.active_fencing_token:
                now = datetime.utcnow()
                # Check for retry
                if job.retry_count < job.max_retries and self._is_retryable(e):
                    job.retry_count += 1
                    job.status = "QUEUED"
                    job.worker_id = None
                    job.lease_timeout = None
                    job.fencing_token = (job.fencing_token or 0) + 1
                    job.phase = f"Retrying task after error (attempt {job.retry_count}/{job.max_retries}): {str(e)[:60]}"
                    job.error_message = str(e)
                    job.error_traceback = tb
                    logger.info(f"Scheduled retry for job {job_id} ({job.retry_count}/{job.max_retries})")
                else:
                    job.status = "FAILED"
                    job.phase = "Failed"
                    job.error_message = str(e)
                    job.error_traceback = tb
                    job.completed_at = now
                    job.lease_timeout = None
                db.commit()
            elif job:
                logger.error(f"Failed job {job_id} had fencing token mismatch; ignoring failure write.")
        finally:
            if renewal_thread:
                renewal_thread.stop()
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
                return ReportService.generate_json_report(db, dataset_id)

            else:
                raise ValueError(f"Unknown background task type: {job_type}")
        finally:
            db.close()

    def _is_retryable(self, exc: Exception) -> bool:
        """Determines if a failure is transient and safe to retry automatically."""
        if isinstance(exc, (ValueError, KeyError, TypeError, json.JSONDecodeError)):
            return False  # Input validation bugs are deterministic, do not retry
        return True

    def run_loop(self):
        """Main execution loop for dedicated worker daemon."""
        self.running = True
        logger.info(f"LogCluster Worker {self.worker_id} started on {self.hostname} (PID: {self.pid}). Listening for jobs...")
        
        last_heartbeat_time = 0
        last_recovery_time = 0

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

            # 3. Acquire and execute next job
            job = self.acquire_next_job()
            if job:
                self.execute_job(job.id)
            else:
                time.sleep(self.poll_interval)

        # Graceful exit
        logger.info(f"Worker {self.worker_id} stopped cleanly.")

    def run_single_job(self, job_id: str):
        """Executes a single specific job (used in synchronous or test modes)."""
        if self.acquire_specific_job(job_id):
            self.execute_job(job_id)

def main():
    worker = LogClusterWorker()
    worker.run_loop()

if __name__ == "__main__":
    main()
