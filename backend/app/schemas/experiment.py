from pydantic import BaseModel, ConfigDict
from typing import Optional, Dict, Any, List
from datetime import datetime

class ExperimentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dataset_id: str
    task_type: str
    algorithm: str
    parameters: str
    metrics: Optional[str] = None
    execution_time_ms: float
    memory_mb: Optional[float] = None
    sample_size: int
    evaluated_samples: Optional[int] = 0
    is_approximate: Optional[bool] = False
    sampling_ratio: Optional[float] = 1.0
    feature_type: Optional[str] = "word_tfidf"
    is_active: Optional[bool] = True
    status: str
    error_message: Optional[str] = None
    summary_text: Optional[str] = None
    created_at: datetime

class ComparisonItem(BaseModel):
    experiment_id: str
    algorithm: str
    task_type: str
    parameters: Dict[str, Any]
    metrics: Dict[str, Any]
    execution_time_ms: float
    sample_size: int
    evaluated_samples: Optional[int] = None
    is_approximate: Optional[bool] = False
    is_active: Optional[bool] = True
    created_at: datetime

class ComparisonMatrixResponse(BaseModel):
    dataset_id: str
    experiments: List[ComparisonItem]

class ActivateExperimentResponse(BaseModel):
    dataset_id: str
    experiment_id: str
    task_type: str
    algorithm: str
    records_updated: int
    message: str
