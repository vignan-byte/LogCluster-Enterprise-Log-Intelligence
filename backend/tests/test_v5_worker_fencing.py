import os
import uuid
import time
import pytest
from datetime import datetime, timedelta

from app.db.session import SessionLocal
from app.models.dataset import Dataset
from app.models.job import ProcessingJob
from app.worker import LogClusterWorker, StaleWorkerFencingException


@pytest.fixture
def fencing_dataset():
    db = SessionLocal()
    # Clear any leftover queued or running jobs to guarantee test isolation
    db.query(ProcessingJob).filter(ProcessingJob.status.in_(["QUEUED", "RUNNING"])).update(
        {"status": "CANCELLED"}, synchronize_session=False
    )
    ds_id = str(uuid.uuid4())
    dataset = Dataset(
        id=ds_id,
        name="Fencing Test Dataset",
        original_filename="fencing.log",
        file_path="/tmp/fencing.log",
        status="READY"
    )
    db.add(dataset)
    db.commit()
    db.close()
    yield ds_id

    db = SessionLocal()
    db.query(ProcessingJob).filter(ProcessingJob.dataset_id == ds_id).delete(synchronize_session=False)
    ds = db.query(Dataset).filter(Dataset.id == ds_id).first()
    if ds:
        db.delete(ds)
    db.commit()
    db.close()


@pytest.fixture(autouse=True)
def clean_job_queue():
    """Ensure no un-acquired QUEUED or RUNNING jobs bleed between fencing tests."""
    db = SessionLocal()
    db.query(ProcessingJob).filter(ProcessingJob.status.in_(["QUEUED", "RUNNING"])).update(
        {"status": "CANCELLED"}, synchronize_session=False
    )
    db.commit()
    db.close()
    yield
    db = SessionLocal()
    db.query(ProcessingJob).filter(ProcessingJob.status.in_(["QUEUED", "RUNNING"])).update(
        {"status": "CANCELLED"}, synchronize_session=False
    )
    db.commit()
    db.close()


def test_fencing_token_monotonically_increments_on_acquisition(fencing_dataset):
    """Verify fencing token increases on every lease acquisition to prevent split-brain writes."""
    db = SessionLocal()
    job_id = str(uuid.uuid4())
    job = ProcessingJob(
        id=job_id,
        dataset_id=fencing_dataset,
        job_type="CLUSTERING",
        status="QUEUED",
        progress=0,
        fencing_token=0
    )
    db.add(job)
    db.commit()
    db.close()

    worker1 = LogClusterWorker(worker_id="worker-node-1", lease_duration_sec=30)
    acquired = worker1.acquire_next_job()
    assert acquired is not None
    assert acquired.id == job_id
    assert acquired.fencing_token == 1
    assert worker1.active_fencing_token == 1

    # Simulate worker 1 dying and lease expiring
    db = SessionLocal()
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    job.lease_timeout = datetime.utcnow() - timedelta(seconds=10)
    db.commit()
    db.close()

    # Recovery worker recovers the lease
    recovery_worker = LogClusterWorker(worker_id="recovery-node")
    recovery_worker.recover_expired_leases()

    db = SessionLocal()
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    assert job.status == "QUEUED"
    assert job.fencing_token == 2  # Incremented on reclamation
    db.close()

    # Worker 2 acquires the requeued job
    worker2 = LogClusterWorker(worker_id="worker-node-2", lease_duration_sec=30)
    acquired2 = worker2.acquire_next_job()
    assert acquired2 is not None
    assert acquired2.id == job_id
    assert acquired2.fencing_token == 3  # Incremented again on acquisition
    assert worker2.active_fencing_token == 3


def test_lease_renewal_asserts_fencing_token(fencing_dataset):
    """Verify worker can renew lease when token matches, but renewal fails if token was bumped."""
    db = SessionLocal()
    job_id = str(uuid.uuid4())
    job = ProcessingJob(
        id=job_id,
        dataset_id=fencing_dataset,
        job_type="ANOMALY_DETECTION",
        status="QUEUED",
        progress=0,
        fencing_token=0
    )
    db.add(job)
    db.commit()
    db.close()

    worker = LogClusterWorker(worker_id="lease-renewer-1", lease_duration_sec=60)
    acquired = worker.acquire_next_job()
    assert acquired is not None
    assert worker.active_fencing_token == 1

    # 1. Renewal should succeed while token matches
    assert worker.renew_job_lease(job_id) is True
    assert worker.lease_lost is False

    # 2. Simulate another node bumping the fencing token in DB
    db = SessionLocal()
    db.query(ProcessingJob).filter(ProcessingJob.id == job_id).update({
        ProcessingJob.fencing_token: 99
    })
    db.commit()
    db.close()

    # 3. Renewal should now fail and mark lease_lost
    assert worker.renew_job_lease(job_id) is False
    assert worker.lease_lost is True


def test_stale_worker_result_rejection(fencing_dataset):
    """Verify that a stale worker cannot commit COMPLETED status if fencing token changed."""
    db = SessionLocal()
    job_id = str(uuid.uuid4())
    job = ProcessingJob(
        id=job_id,
        dataset_id=fencing_dataset,
        job_type="VISUALIZATION",
        status="QUEUED",
        progress=0,
        fencing_token=0
    )
    db.add(job)
    db.commit()
    db.close()

    worker = LogClusterWorker(worker_id="slow-worker", lease_duration_sec=10)
    acquired = worker.acquire_next_job()
    assert acquired is not None

    # Simulate split-brain: another worker superseded this job and bumped fencing_token
    db = SessionLocal()
    db.query(ProcessingJob).filter(ProcessingJob.id == job_id).update({
        ProcessingJob.fencing_token: 42,
        ProcessingJob.worker_id: "new-master-worker"
    })
    db.commit()
    db.close()

    # When the stale worker tries to execute or complete, it must not overwrite the new master's state
    worker.execute_job(job_id)

    # Check database state: status must NOT be COMPLETED by slow-worker
    db = SessionLocal()
    job_after = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    assert job_after.worker_id == "new-master-worker"
    assert job_after.fencing_token == 42
    assert job_after.status != "COMPLETED"
    db.close()


def test_concurrent_worker_contention(fencing_dataset):
    """Verify that among multiple competing workers, exactly one successfully leases the job."""
    db = SessionLocal()
    job_id = str(uuid.uuid4())
    job = ProcessingJob(
        id=job_id,
        dataset_id=fencing_dataset,
        job_type="CLUSTERING",
        status="QUEUED",
        progress=0,
        fencing_token=0
    )
    db.add(job)
    db.commit()
    db.close()

    w1 = LogClusterWorker(worker_id="contender-1")
    w2 = LogClusterWorker(worker_id="contender-2")
    w3 = LogClusterWorker(worker_id="contender-3")

    acquisitions = []
    for w in [w1, w2, w3]:
        acq = w.acquire_next_job()
        if acq is not None:
            acquisitions.append((w.worker_id, acq))

    # Exactly one worker wins the race
    assert len(acquisitions) == 1
    winner_worker_id, won_job = acquisitions[0]
    assert won_job.id == job_id
    assert won_job.fencing_token == 1

    db = SessionLocal()
    db_job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    assert db_job.status == "RUNNING"
    assert db_job.worker_id == winner_worker_id
    assert db_job.fencing_token == 1
    db.close()
