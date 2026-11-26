from pydantic import BaseModel
from typing import Optional, Dict, Any

class JobResponse(BaseModel):
    job_id: str
    task_type: str
    status: str
    progress: float
    message: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    created_at: float
    completed_at: Optional[float] = None
