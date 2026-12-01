from pydantic import BaseModel
from typing import Optional, Dict, Any


class JobResponse(BaseModel):
    job_id: str
    dataset_id: Optional[str] = None
    task_type: str
    execution_mode: Optional[str] = "DURABLE_QUEUE"
    status: str
    progress: float
    phase: Optional[str] = None
    worker_id: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 2
    message: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    created_at: float
    completed_at: Optional[float] = None
