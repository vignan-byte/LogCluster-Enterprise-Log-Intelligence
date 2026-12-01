import re
from typing import Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.core.security import assert_dataset_read_access, get_optional_user
from app.db.session import get_db
from app.models.dataset import Dataset
from app.models.user import UserAccount
from app.schemas.log_record import PaginatedLogsResponse, LogRecordResponse, LogQueryFilters
from app.services.log_service import LogService

router = APIRouter()


def _safe_filename_token(val: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "", val or "")
    return cleaned[:64] or "dataset"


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
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_read_access(dataset, user)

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
        sort_desc=sort_desc,
    )
    try:
        return LogService.query_logs(db, dataset_id, filters, page=page, page_size=page_size)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{dataset_id}/export")
def export_filtered_logs(
    dataset_id: str,
    format: str = Query("csv", pattern="^(csv|json)$"),
    query: Optional[str] = Query(None),
    use_regex: bool = Query(False),
    level: Optional[str] = Query(None),
    service: Optional[str] = Query(None),
    source: Optional[str] = Query(None),
    cluster_id: Optional[int] = Query(None),
    is_anomaly: Optional[bool] = Query(None),
    start_time: Optional[datetime] = Query(None),
    end_time: Optional[datetime] = Query(None),
    sort_by: str = Query("line_number"),
    sort_desc: bool = Query(False),
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_read_access(dataset, user)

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
        sort_desc=sort_desc,
    )
    try:
        content, media_type = LogService.export_filtered_logs(db, dataset_id, filters, export_format=format)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    safe_id = _safe_filename_token(dataset_id)
    ext = "json" if format.lower() == "json" else "csv"
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="logcluster_{safe_id}_logs.{ext}"'},
    )


@router.get("/{dataset_id}/detail/{log_id}", response_model=LogRecordResponse)
def get_log_detail(
    dataset_id: str,
    log_id: str,
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_read_access(dataset, user)
    record = LogService.get_log_by_id(db, log_id)
    if not record or record.dataset_id != dataset_id:
        raise HTTPException(status_code=404, detail="Log record not found")
    return LogRecordResponse.model_validate(record)
