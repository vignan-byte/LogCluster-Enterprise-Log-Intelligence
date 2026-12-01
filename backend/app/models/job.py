import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, DateTime, Text, Boolean, Index, text
from app.db.session import Base


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    dataset_id = Column(String(36), nullable=False, index=True)
    job_type = Column(String(50), nullable=False, index=True)  # CLUSTERING, ANOMALY_DETECTION, VISUALIZATION, DATASET_INGESTION, REPORT_GENERATION, MODEL_COMPARISON
    execution_mode = Column(String(30), default="DURABLE_QUEUE", nullable=False, index=True)  # DURABLE_QUEUE or LEGACY_INLINE
    status = Column(String(50), default="QUEUED", index=True)  # QUEUED, RUNNING, COMPLETED, FAILED, CANCELLED
    progress = Column(Integer, default=0)
    phase = Column(String(100), nullable=True)  # Descriptive current stage

    # Distributed Worker Leasing & Heartbeat & Fencing
    worker_id = Column(String(100), nullable=True, index=True)
    lease_timeout = Column(DateTime, nullable=True, index=True)
    fencing_token = Column(Integer, default=0, nullable=False)
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=2)
    cancellation_requested = Column(Boolean, default=False)

    # Task Inputs & Outputs
    payload_json = Column(Text, nullable=True)
    result_summary = Column(Text, nullable=True)
    error_message = Column(Text, nullable=True)
    error_traceback = Column(Text, nullable=True)

    started_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)


Index("idx_jobs_status_lease", ProcessingJob.status, ProcessingJob.lease_timeout)
Index("idx_jobs_dataset_type", ProcessingJob.dataset_id, ProcessingJob.job_type, ProcessingJob.status)
Index(
    "uq_active_job_dataset_type",
    ProcessingJob.dataset_id,
    ProcessingJob.job_type,
    unique=True,
    sqlite_where=text("status IN ('QUEUED', 'RUNNING')"),
)


class WorkerHeartbeat(Base):
    __tablename__ = "worker_heartbeats"

    worker_id = Column(String(100), primary_key=True)
    hostname = Column(String(100), nullable=False)
    pid = Column(Integer, nullable=False)
    last_heartbeat = Column(DateTime, default=datetime.utcnow, index=True)
    status = Column(String(30), default="ACTIVE")
    started_at = Column(DateTime, default=datetime.utcnow)
