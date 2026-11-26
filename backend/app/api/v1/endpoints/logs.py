from typing import Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.log_record import PaginatedLogsResponse, LogRecordResponse, LogQueryFilters
from app.services.log_service import LogService

router = APIRouter()

@router.get("/{dataset_id}", response_model=PaginatedLogsResponse)
def get_logs(
    dataset_id: str,
    query: Optional[str] = Query(None, description="Search term in message or template"),
    use_regex: bool = Query(False, description="Enable regex search"),
    level: Optional[str] = Query(None, description="Filter by severity level"),
    service: Optional[str] = Query(None, description="Filter by service"),
    source: Optional[str] = Query(None, description="Filter by source"),
    cluster_id: Optional[int] = Query(None, description="Filter by cluster ID (-1 for noise)"),
    is_anomaly: Optional[bool] = Query(None, description="Filter only anomalous events"),
    start_time: Optional[datetime] = Query(None, description="Earliest timestamp"),
    end_time: Optional[datetime] = Query(None, description="Latest timestamp"),
    sort_by: str = Query("line_number", description="line_number, timestamp, or anomaly_score"),
    sort_desc: bool = Query(False, description="Sort descending"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=200, description="Items per page"),
    db: Session = Depends(get_db)
):
    filters = LogQueryFilters(
        query=query,
        use_regex=use_regex,
        level=level,
        service=service,
        source=source,
        cluster_id=cluster_id,
        is_anomaly=is_anomaly,
        start_time=start_time,
        end_time=end_time,
        sort_by=sort_by,
        sort_desc=sort_desc
    )
    return LogService.query_logs(db, dataset_id, filters, page=page, page_size=page_size)

@router.get("/{dataset_id}/detail/{log_id}", response_model=LogRecordResponse)
def get_log_detail(dataset_id: str, log_id: str, db: Session = Depends(get_db)):
    record = LogService.get_log_by_id(db, log_id)
    if not record or record.dataset_id != dataset_id:
        raise HTTPException(status_code=404, detail="Log record not found")
    return LogRecordResponse.model_validate(record)
