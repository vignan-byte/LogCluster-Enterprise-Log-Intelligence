from pydantic import BaseModel, ConfigDict
from typing import Optional, List
from datetime import datetime

class LogRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dataset_id: str
    line_number: int
    raw_text: str
    cleaned_text: str
    template: Optional[str] = None
    timestamp: Optional[datetime] = None
    timestamp_str: Optional[str] = None
    level: str
    source: str
    service: str
    message: str
    is_duplicate: bool
    cluster_id: Optional[int] = None
    cluster_algorithm: Optional[str] = None
    anomaly_score: Optional[float] = None
    is_anomaly: bool
    anomaly_algorithm: Optional[str] = None
    outlier_type: Optional[str] = None
    coord_x: Optional[float] = None
    coord_y: Optional[float] = None

class PaginatedLogsResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    items: List[LogRecordResponse]

class LogQueryFilters(BaseModel):
    query: Optional[str] = None
    use_regex: bool = False
    level: Optional[str] = None
    service: Optional[str] = None
    source: Optional[str] = None
    cluster_id: Optional[int] = None
    is_anomaly: Optional[bool] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    sort_by: str = "line_number"  # line_number, timestamp, anomaly_score
    sort_desc: bool = False
