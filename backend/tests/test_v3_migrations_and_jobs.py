import os
import tempfile
import time
import pytest
from datetime import datetime
from sqlalchemy import create_engine

from app.db.session import SessionLocal
from app.db.migrations import run_db_migrations, recover_interrupted_jobs
from app.services.job_service import JobService, JobConflictError
from app.models.job import ProcessingJob
from app.ml.preprocessing.cleaner import LogCleaner

def test_fresh_database_alembic_migrations():
    """Verify that Alembic runs successfully from scratch on a completely fresh database."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        tmp_path = tmp.name

    try:
        db_url = f"sqlite:///{tmp_path.replace(os.sep, '/')}"
        run_db_migrations(db_url=db_url)

        # Connect and check that all tables were created
        engine = create_engine(db_url)
        try:
            with engine.connect() as conn:
                from sqlalchemy import inspect
                inspector = inspect(engine)
                tables = set(inspector.get_table_names())
                
                required_tables = {
                    "datasets", "log_records", "processing_jobs", "ml_experiments",
                    "cluster_assignments", "anomaly_results", "projection_results",
                    "investigation_notes", "incident_candidates", "alembic_version"
                }
                assert required_tables.issubset(tables), f"Missing tables: {required_tables - tables}"
        finally:
            engine.dispose()
    finally:
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except Exception:
            pass

def test_recover_interrupted_jobs():
    """Verify startup recovers any dangling or orphaned RUNNING/QUEUED jobs."""
    db = SessionLocal()
    try:
        j1 = ProcessingJob(
            id="test-dangling-1",
            dataset_id="ds-restart",
            job_type="CLUSTERING",
            status="RUNNING",
            progress=45,
            started_at=datetime.utcnow()
        )
        j2 = ProcessingJob(
            id="test-dangling-2",
            dataset_id="ds-restart",
            job_type="ANOMALY_DETECTION",
            status="QUEUED",
            progress=0,
            started_at=datetime.utcnow()
        )
        j3 = ProcessingJob(
            id="test-dangling-3",
            dataset_id="ds-restart",
            job_type="VISUALIZATION",
            status="COMPLETED",
            progress=100,
            started_at=datetime.utcnow()
        )
        db.add_all([j1, j2, j3])
        db.commit()

        recovered = recover_interrupted_jobs(db)
        assert recovered >= 2

        # Verify statuses
        r1 = db.query(ProcessingJob).filter(ProcessingJob.id == "test-dangling-1").first()
        assert r1.status == "FAILED"
        assert "interrupted by server restart" in r1.error_message
        assert r1.completed_at is not None

        r2 = db.query(ProcessingJob).filter(ProcessingJob.id == "test-dangling-2").first()
        assert r2.status == "FAILED"

        r3 = db.query(ProcessingJob).filter(ProcessingJob.id == "test-dangling-3").first()
        assert r3.status == "COMPLETED"
    finally:
        # Cleanup
        db.query(ProcessingJob).filter(ProcessingJob.id.in_(["test-dangling-1", "test-dangling-2", "test-dangling-3"])).delete()
        db.commit()
        db.close()

def test_job_service_worker_execution_and_progress():
    """Verify background job worker execution, progress callbacks, and completion."""
    def sample_workload(progress_callback=None):
        if progress_callback:
            progress_callback(30, "Phase 1")
            progress_callback(70, "Phase 2")
        return {"status": "ok", "items_processed": 42}

    job_id = JobService.submit_job(
        sample_workload,
        job_type="TEST_TASK",
        dataset_id="test-dataset-worker"
    )
    assert job_id is not None

    # Poll briefly for completion
    for _ in range(30):
        status = JobService.get_job_status(job_id)
        if status and status["status"] in ("COMPLETED", "FAILED"):
            break
        time.sleep(0.05)

    final_status = JobService.get_job_status(job_id)
    assert final_status is not None
    assert final_status["status"] == "COMPLETED"
    assert final_status["progress"] == 1.0
    assert final_status["result"]["items_processed"] == 42

def test_job_service_conflict_prevention():
    """Verify concurrent duplicate submissions for same (dataset_id, task_type) are rejected."""
    ds_id = "test-conflict-ds"
    task = "CLUSTERING_TEST"

    # Block worker with sleep
    def long_workload(progress_callback=None):
        time.sleep(0.4)
        return {"done": True}

    job_id1 = JobService.submit_job(long_workload, job_type=task, dataset_id=ds_id)
    assert job_id1 is not None

    # Immediate second submission must raise JobConflictError
    with pytest.raises(JobConflictError):
        JobService.check_conflict(ds_id, task)

    # Wait for completion
    for _ in range(30):
        st = JobService.get_job_status(job_id1)
        if st and st["status"] == "COMPLETED":
            break
        time.sleep(0.05)

def test_job_service_cancellation():
    """Verify cancelling a queued or running job."""
    ds_id = "test-cancel-ds"
    task = "CANCEL_TEST"

    def cancelable_workload(progress_callback=None):
        for i in range(10):
            if progress_callback:
                progress_callback(i * 10, f"Step {i}")
            time.sleep(0.05)
        return {"done": True}

    job_id = JobService.submit_job(cancelable_workload, job_type=task, dataset_id=ds_id)
    
    # Request cancellation
    canceled = JobService.cancel_job(job_id)
    assert canceled is True

    time.sleep(0.15)
    st = JobService.get_job_status(job_id)
    assert st is not None
    assert st["status"] == "CANCELLED"
    assert "cancel" in (st["message"] or "").lower()

def test_credential_and_token_redaction():
    """Verify LogCleaner redacts JWTs, Bearer tokens, secrets, passwords, and cookies."""
    sensitive_log = (
        '2026-11-23 10:00:00 [AUTH] User logged in with Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.xyz '
        'password=SuperSecretPassword123! api_key=ak_live_abcdef123456 sessionid=sess_999888777 from 192.168.1.1'
    )

    cleaned = LogCleaner.clean_text(sensitive_log)
    assert "supersecretpassword123!" not in cleaned
    assert "ak_live_abcdef123456" not in cleaned
    assert "eyjhbgcioijsuzi1niisinr5cci6ikpxvwn9" not in cleaned
    assert "sess_999888777" not in cleaned
    assert "password=[redacted]" in cleaned
    assert "api_key=[redacted]" in cleaned
    assert "bearer [redacted]" in cleaned

    template = LogCleaner.extract_template(sensitive_log)
    assert "SuperSecretPassword123!" not in template
    assert "ak_live_abcdef123456" not in template
    assert "password=<SECRET>" in template
    assert "api_key=<SECRET>" in template
    assert "Bearer <TOKEN>" in template
    assert "<*>" in template  # IP normalized
