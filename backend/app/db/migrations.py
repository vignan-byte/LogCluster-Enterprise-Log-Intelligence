import logging
from pathlib import Path
from typing import Optional
from datetime import datetime, timedelta

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from app.core.config import settings
from app.db.session import SessionLocal

logger = logging.getLogger("app.db.migrations")


def get_alembic_config(db_url: Optional[str] = None) -> Config:
    """Build Alembic configuration resolving path to alembic.ini."""
    base_dir = Path(__file__).resolve().parent.parent.parent
    ini_path = base_dir / "alembic.ini"

    if not ini_path.exists():
        raise FileNotFoundError(f"Alembic configuration file not found at {ini_path}")

    cfg = Config(str(ini_path))
    cfg.set_main_option("script_location", str(base_dir / "alembic"))

    target_url = db_url or settings.DATABASE_URL
    cfg.set_main_option("sqlalchemy.url", target_url)
    return cfg


def get_current_revision(db_url: Optional[str] = None) -> str:
    """Dynamically query the current Alembic schema revision from the database."""
    target_url = db_url or settings.DATABASE_URL
    if db_url:
        eng = create_engine(target_url, connect_args={"check_same_thread": False} if target_url.startswith("sqlite") else {})
        try:
            with eng.connect() as conn:
                res = conn.execute(text("SELECT version_num FROM alembic_version LIMIT 1")).scalar()
                return str(res) if res else "uninitialized"
        except Exception:
            return "uninitialized"
        finally:
            eng.dispose()

    db = SessionLocal()
    try:
        res = db.execute(text("SELECT version_num FROM alembic_version LIMIT 1")).scalar()
        return str(res) if res else "uninitialized"
    except Exception:
        return "uninitialized"
    finally:
        db.close()


def run_db_migrations(db_url: Optional[str] = None) -> None:
    """Run all pending Alembic migrations up to head.
    Raises RuntimeError on failure with diagnostic details.
    """
    try:
        logger.info("Applying database migrations via Alembic...")
        cfg = get_alembic_config(db_url)
        command.upgrade(cfg, "head")
        rev = get_current_revision(db_url)
        logger.info(f"Database migrations applied successfully (revision={rev}).")
    except Exception as exc:
        msg = f"Database migration failed: {exc}"
        logger.error(msg, exc_info=True)
        raise RuntimeError(msg) from exc


def recover_interrupted_jobs(session=None, preserve_queued: bool = True) -> int:
    """
    Safely recover interrupted background jobs on startup:
    - Never interferes with RUNNING jobs owned by another healthy worker whose lease is still valid.
    - Marks LEGACY_INLINE / payload-less dangling jobs as FAILED (in-memory callables cannot survive restarts).
    - Preserves valid QUEUED DURABLE_QUEUE jobs across restarts so the hosted/standalone worker picks them up.
    - Requeues orphaned or expired RUNNING DURABLE_QUEUE jobs (bumping fencing_token & retry_count)
      if retries remain, or marks them FAILED when retries are exhausted.
    """
    should_close = False
    if session is None:
        session = SessionLocal()
        should_close = True

    recovered_count = 0
    try:
        from app.models.job import ProcessingJob, WorkerHeartbeat

        now = datetime.utcnow()
        heartbeat_cutoff = now - timedelta(seconds=30)

        healthy_worker_ids = {
            row[0]
            for row in session.query(WorkerHeartbeat.worker_id)
            .filter(
                WorkerHeartbeat.status == "ACTIVE",
                WorkerHeartbeat.last_heartbeat >= heartbeat_cutoff,
            )
            .all()
        }

        dangling_jobs = session.query(ProcessingJob).filter(
            ProcessingJob.status.in_(["RUNNING", "QUEUED", "PENDING"])
        ).all()

        for job in dangling_jobs:
            is_durable = (
                getattr(job, "execution_mode", "DURABLE_QUEUE") == "DURABLE_QUEUE"
                and job.payload_json is not None
            )

            # Valid QUEUED durable jobs survive restart and remain queued for worker acquisition
            if job.status == "QUEUED" and preserve_queued and is_durable:
                continue

            # Never touch RUNNING jobs owned by another healthy worker with a live lease
            if job.status == "RUNNING" and job.worker_id in healthy_worker_ids:
                if job.lease_timeout is None or job.lease_timeout >= now:
                    continue

            # Legacy inline jobs or payload-less queued jobs cannot survive process restarts
            if not is_durable:
                job.status = "FAILED"
                job.phase = "Failed (interrupted on restart)"
                job.error_message = "Job execution interrupted by server restart/shutdown."
                job.lease_timeout = None
                job.completed_at = now
                recovered_count += 1
                continue

            # Durable RUNNING/PENDING job whose worker died or lease expired
            job.fencing_token = (job.fencing_token or 0) + 1
            if (job.retry_count or 0) < (job.max_retries or 0):
                job.retry_count = (job.retry_count or 0) + 1
                job.status = "QUEUED"
                job.worker_id = None
                job.lease_timeout = None
                job.phase = f"Requeued after restart recovery (attempt {job.retry_count}/{job.max_retries})"
            else:
                job.status = "FAILED"
                job.phase = "Failed (interrupted on restart)"
                job.error_message = "Job execution interrupted by server restart/shutdown and exceeded retries."
                job.lease_timeout = None
                job.completed_at = now
            recovered_count += 1

        if recovered_count > 0:
            session.commit()
            logger.warning(f"Recovered/cleaned up {recovered_count} interrupted background jobs on startup.")
    except Exception as e:
        logger.error(f"Error recovering interrupted jobs: {e}")
        session.rollback()
    finally:
        if should_close:
            session.close()

    return recovered_count
