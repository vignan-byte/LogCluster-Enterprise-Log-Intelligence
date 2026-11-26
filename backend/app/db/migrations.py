import logging
import os
from pathlib import Path
from typing import Optional
from datetime import datetime

from alembic import command
from alembic.config import Config
from sqlalchemy import text
from app.core.config import settings
from app.db.session import SessionLocal

logger = logging.getLogger("app.db.migrations")

def get_alembic_config(db_url: Optional[str] = None) -> Config:
    """Build Alembic configuration resolving path to alembic.ini."""
    # Locate alembic.ini from backend root
    base_dir = Path(__file__).resolve().parent.parent.parent
    ini_path = base_dir / "alembic.ini"
    
    if not ini_path.exists():
        raise FileNotFoundError(f"Alembic configuration file not found at {ini_path}")
        
    cfg = Config(str(ini_path))
    # Set script location explicitly
    cfg.set_main_option("script_location", str(base_dir / "alembic"))
    
    target_url = db_url or settings.DATABASE_URL
    cfg.set_main_option("sqlalchemy.url", target_url)
    return cfg

def run_db_migrations(db_url: Optional[str] = None) -> None:
    """Run all pending Alembic migrations up to head.
    Raises RuntimeError on failure with diagnostic details.
    """
    try:
        logger.info("Applying database migrations via Alembic...")
        cfg = get_alembic_config(db_url)
        command.upgrade(cfg, "head")
        logger.info("Database migrations applied successfully.")
    except Exception as exc:
        msg = f"Database migration failed: {exc}"
        logger.error(msg, exc_info=True)
        raise RuntimeError(msg) from exc

def recover_interrupted_jobs(session=None) -> int:
    """Marks any dangling RUNNING or QUEUED background jobs as FAILED due to restart."""
    should_close = False
    if session is None:
        session = SessionLocal()
        should_close = True
        
    recovered_count = 0
    try:
        from app.models.job import ProcessingJob
        dangling_jobs = session.query(ProcessingJob).filter(
            ProcessingJob.status.in_(["RUNNING", "QUEUED", "PENDING"])
        ).all()
        
        for job in dangling_jobs:
            job.status = "FAILED"
            job.error_message = "Job execution interrupted by server restart/shutdown."
            job.completed_at = datetime.utcnow()
            recovered_count += 1
            
        if recovered_count > 0:
            session.commit()
            logger.warning(f"Cleaned up {recovered_count} dangling/interrupted background jobs on startup.")
    except Exception as e:
        logger.error(f"Error recovering interrupted jobs: {e}")
        session.rollback()
    finally:
        if should_close:
            session.close()
            
    return recovered_count
