import os
import uuid
import pytest
from datetime import datetime, timedelta

from app.db.session import SessionLocal
from app.models.dataset import Dataset
from app.models.job import ProcessingJob, WorkerHeartbeat
from app.worker import LogClusterWorker


@pytest.fixture
def test_dataset():
    db = SessionLocal()
    ds_id = str(uuid.uuid4())
    dataset = Dataset(
        id=ds_id,
        name="Worker Resilience Test Dataset",
        original_filename="resilience.log",
        file_path="/tmp/resilience.log",
        status="READY"
    )
    db.add(dataset)
    db.commit()
    db.close()
    yield ds_id

    # Teardown
    db = SessionLocal()
    ds = db.query(Dataset).filter(Dataset.id == ds_id).first()
    if ds:
        db.delete(ds)
        db.commit()
    db.close()


def test_worker_heartbeat_recording():
    """Verify background worker persists its active heartbeat."""
    worker = LogClusterWorker(worker_id="test-worker-alpha-01")
    worker.running = True
    worker.register_heartbeat()

    db = SessionLocal()
    try:
        hb = db.query(WorkerHeartbeat).filter(WorkerHeartbeat.worker_id == "test-worker-alpha-01").first()
        assert hb is not None
        assert hb.hostname == worker.hostname
        assert hb.pid == os.getpid()
        assert hb.status == "ACTIVE"
        assert (datetime.utcnow() - hb.last_heartbeat).total_seconds() < 5
    finally:
        db.close()


def test_worker_atomic_job_leasing(test_dataset):
    """Verify worker atomically claims queued jobs with lease timeouts."""
    db = SessionLocal()
    job_id = str(uuid.uuid4())
    job = ProcessingJob(
        id=job_id,
        dataset_id=test_dataset,
        job_type="CLUSTERING",
        status="QUEUED",
        progress=0
    )
    db.add(job)
    db.commit()
    db.close()

    worker = LogClusterWorker(worker_id="test-worker-leasing-02", lease_duration_sec=30)
    acquired = worker.acquire_next_job()
    assert acquired is not None
    assert acquired.id == job_id
    assert acquired.status == "RUNNING"
    assert acquired.worker_id == "test-worker-leasing-02"
    assert acquired.lease_timeout is not None

    # Verify in DB
    db = SessionLocal()
    try:
        db_job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
        assert db_job.status == "RUNNING"
        assert db_job.worker_id == "test-worker-leasing-02"
    finally:
        db.close()


def test_worker_lease_reclamation_and_retry(test_dataset):
    """Verify dead worker jobs with expired leases are automatically reclaimed and requeued."""
    db = SessionLocal()
    job_id = str(uuid.uuid4())
    past_time = datetime.utcnow() - timedelta(seconds=120)
    job = ProcessingJob(
        id=job_id,
        dataset_id=test_dataset,
        job_type="ANOMALY_DETECTION",
        status="RUNNING",
        worker_id="dead-worker-pid-99999",
        lease_timeout=past_time,
        retry_count=0,
        max_retries=2
    )
    db.add(job)
    db.commit()
    db.close()

    worker = LogClusterWorker(worker_id="test-worker-reclaimer-03")
    worker.recover_expired_leases()

    db = SessionLocal()
    try:
        recovered = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
        assert recovered.status == "QUEUED"
        assert recovered.worker_id is None
        assert recovered.retry_count == 1
        assert "Requeued after worker lease timeout" in recovered.phase
    finally:
        db.close()


def test_worker_retry_exhaustion_marks_failed(test_dataset):
    """Verify jobs that exceed max_retries on lease expiry are marked FAILED."""
    db = SessionLocal()
    job_id = str(uuid.uuid4())
    past_time = datetime.utcnow() - timedelta(seconds=120)
    job = ProcessingJob(
        id=job_id,
        dataset_id=test_dataset,
        job_type="VISUALIZATION",
        status="RUNNING",
        worker_id="crashed-worker-pid-88888",
        lease_timeout=past_time,
        retry_count=2,
        max_retries=2
    )
    db.add(job)
    db.commit()
    db.close()

    worker = LogClusterWorker(worker_id="test-worker-reclaimer-04")
    worker.recover_expired_leases()

    db = SessionLocal()
    try:
        failed_job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
        assert failed_job.status == "FAILED"
        assert "exceeded maximum retries" in failed_job.error_message
        assert failed_job.completed_at is not None
    finally:
        db.close()
