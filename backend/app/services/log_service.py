import re
from typing import Optional, List, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, desc, asc

from app.models.log_record import LogRecord
from app.schemas.log_record import LogQueryFilters, PaginatedLogsResponse, LogRecordResponse

class LogService:
    @staticmethod
    def query_logs(
        db: Session,
        dataset_id: str,
        filters: LogQueryFilters,
        page: int = 1,
        page_size: int = 50
    ) -> PaginatedLogsResponse:
        query = db.query(LogRecord).filter(LogRecord.dataset_id == dataset_id)
        
        # Text or Regex filter
        if filters.query:
            q_str = filters.query.strip()
            if filters.use_regex:
                # SQLite supports REGEXP with extension or custom function; fall back to LIKE or Python filter
                query = query.filter(
                    or_(
                        LogRecord.message.op("REGEXP")(q_str) if db.bind.dialect.name != "sqlite" else LogRecord.message.ilike(f"%{q_str}%"),
                        LogRecord.template.ilike(f"%{q_str}%")
                    )
                )
            else:
                query = query.filter(
                    or_(
                        LogRecord.message.ilike(f"%{q_str}%"),
                        LogRecord.template.ilike(f"%{q_str}%"),
                        LogRecord.raw_text.ilike(f"%{q_str}%")
                    )
                )
                
        # Severity level filter
        if filters.level:
            query = query.filter(LogRecord.level == filters.level.upper())
            
        # Service filter
        if filters.service:
            query = query.filter(LogRecord.service == filters.service)
            
        # Source filter
        if filters.source:
            query = query.filter(LogRecord.source == filters.source)
            
        # Cluster filter (-1 for noise, None for all)
        if filters.cluster_id is not None:
            query = query.filter(LogRecord.cluster_id == filters.cluster_id)
            
        # Anomaly filter
        if filters.is_anomaly is not None:
            query = query.filter(LogRecord.is_anomaly == filters.is_anomaly)
            
        # Time range
        if filters.start_time:
            query = query.filter(LogRecord.timestamp >= filters.start_time)
        if filters.end_time:
            query = query.filter(LogRecord.timestamp <= filters.end_time)
            
        # Sorting
        sort_col = LogRecord.line_number
        if filters.sort_by == "timestamp":
            sort_col = LogRecord.timestamp
        elif filters.sort_by == "anomaly_score":
            sort_col = LogRecord.anomaly_score
            
        query = query.order_by(desc(sort_col) if filters.sort_desc else asc(sort_col))
        
        total = query.count()
        offset = (page - 1) * page_size
        records = query.offset(offset).limit(page_size).all()
        
        items = [LogRecordResponse.model_validate(r) for r in records]
        total_pages = (total + page_size - 1) // page_size if page_size > 0 else 1
        
        return PaginatedLogsResponse(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            items=items
        )

    @staticmethod
    def get_log_by_id(db: Session, log_id: str) -> Optional[LogRecord]:
        return db.query(LogRecord).filter(LogRecord.id == log_id).first()
