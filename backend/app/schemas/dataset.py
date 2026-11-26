from pydantic import BaseModel, ConfigDict
from typing import Optional, Dict, Any, List
from datetime import datetime

class DatasetBase(BaseModel):
    name: str

class DatasetCreate(DatasetBase):
    pass

class DatasetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    original_filename: str
    file_size_bytes: int
    format_type: str
    total_lines: int
    parsed_count: int
    malformed_count: int
    duplicate_count: int
    status: str
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime

class DatasetListResponse(BaseModel):
    total: int
    items: List[DatasetResponse]

class DatasetStats(BaseModel):
    dataset_id: str
    total_logs: int
    level_counts: Dict[str, int]
    service_counts: Dict[str, int]
    source_counts: Dict[str, int]
    cluster_count: int
    anomaly_count: int
    anomaly_percentage: float
    earliest_timestamp: Optional[datetime] = None
    latest_timestamp: Optional[datetime] = None
