import csv
import io
import json
import re
from typing import Optional, List
from sqlalchemy.orm import Session
from sqlalchemy import or_, desc, asc

from app.models.log_record import LogRecord
from app.schemas.log_record import LogQueryFilters, PaginatedLogsResponse, LogRecordResponse

_MAX_REGEX_LEN = 128
_REDOS_PATTERNS = re.compile(r"\([^)]*[+*][^)]*\)[+*?{]|\.\*.*\.\*")


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def validate_and_compile_regex(pattern: str) -> re.Pattern:
    if len(pattern) > _MAX_REGEX_LEN:
        raise ValueError(f"Regex pattern too long (max {_MAX_REGEX_LEN} characters).")
    if _REDOS_PATTERNS.search(pattern):
        raise ValueError("Regex pattern rejected due to nested/catastrophic quantifier complexity.")
    try:
        return re.compile(pattern, re.IGNORECASE)
    except re.error as exc:
        raise ValueError(f"Invalid regular expression: {exc}") from exc


class LogService:
    @staticmethod
    def _build_base_query(db: Session, dataset_id: str, filters: LogQueryFilters):
        query = db.query(LogRecord).filter(LogRecord.dataset_id == dataset_id)

        if filters.query and not filters.use_regex:
            esc = _escape_like(filters.query.strip())
            pattern = f"%{esc}%"
            query = query.filter(
                or_(
                    LogRecord.message.ilike(pattern, escape="\\"),
                    LogRecord.template.ilike(pattern, escape="\\"),
                    LogRecord.raw_text.ilike(pattern, escape="\\"),
                )
            )

        if filters.level:
            query = query.filter(LogRecord.level == filters.level.upper())
        if filters.service:
            query = query.filter(LogRecord.service == filters.service)
        if filters.source:
            query = query.filter(LogRecord.source == filters.source)
        if filters.cluster_id is not None:
            query = query.filter(LogRecord.cluster_id == filters.cluster_id)
        if filters.is_anomaly is not None:
            query = query.filter(LogRecord.is_anomaly == filters.is_anomaly)
        if filters.start_time:
            query = query.filter(LogRecord.timestamp >= filters.start_time)
        if filters.end_time:
            query = query.filter(LogRecord.timestamp <= filters.end_time)

        sort_col = LogRecord.line_number
        if filters.sort_by == "timestamp":
            sort_col = LogRecord.timestamp
        elif filters.sort_by == "anomaly_score":
            sort_col = LogRecord.anomaly_score

        return query.order_by(desc(sort_col) if filters.sort_desc else asc(sort_col))

    @classmethod
    def query_logs(
        cls,
        db: Session,
        dataset_id: str,
        filters: LogQueryFilters,
        page: int = 1,
        page_size: int = 50,
    ) -> PaginatedLogsResponse:
        query = cls._build_base_query(db, dataset_id, filters)

        if filters.query and filters.use_regex:
            compiled = validate_and_compile_regex(filters.query.strip())
            # Apply SQL prefilters first, then bounded Python regex evaluation (safe across SQLite & Postgres)
            candidates = query.all()
            matched = [
                r
                for r in candidates
                if compiled.search(r.message or "")
                or compiled.search(r.template or "")
                or compiled.search(r.raw_text or "")
            ]
            total = len(matched)
            offset = (page - 1) * page_size
            records = matched[offset : offset + page_size]
        else:
            total = query.count()
            offset = (page - 1) * page_size
            records = query.offset(offset).limit(page_size).all()

        items = [LogRecordResponse.model_validate(r) for r in records]
        total_pages = (total + page_size - 1) // page_size if (total > 0 and page_size > 0) else 0

        return PaginatedLogsResponse(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            items=items,
        )

    @classmethod
    def export_filtered_logs(
        cls,
        db: Session,
        dataset_id: str,
        filters: LogQueryFilters,
        export_format: str = "csv",
        limit: int = 25000,
    ) -> tuple[str, str]:
        query = cls._build_base_query(db, dataset_id, filters)
        records: List[LogRecord]
        if filters.query and filters.use_regex:
            compiled = validate_and_compile_regex(filters.query.strip())
            records = [
                r
                for r in query.limit(limit).all()
                if compiled.search(r.message or "")
                or compiled.search(r.template or "")
                or compiled.search(r.raw_text or "")
            ]
        else:
            records = query.limit(limit).all()

        fmt = (export_format or "csv").lower()
        if fmt == "json":
            payload = [
                {
                    "line_number": r.line_number,
                    "timestamp": r.timestamp.isoformat() if r.timestamp else r.timestamp_str,
                    "level": r.level,
                    "service": r.service,
                    "source": r.source,
                    "cluster_id": r.cluster_id,
                    "is_anomaly": bool(r.is_anomaly),
                    "anomaly_score": r.anomaly_score,
                    "outlier_type": r.outlier_type,
                    "template": r.template,
                    "message": r.message,
                }
                for r in records
            ]
            return json.dumps({"dataset_id": dataset_id, "count": len(payload), "items": payload}, indent=2), "application/json"

        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "line_number", "timestamp", "level", "service", "source",
            "cluster_id", "is_anomaly", "anomaly_score", "outlier_type",
            "template", "message",
        ])
        for r in records:
            writer.writerow([
                r.line_number,
                r.timestamp.isoformat() if r.timestamp else (r.timestamp_str or ""),
                r.level,
                r.service,
                r.source,
                r.cluster_id if r.cluster_id is not None else "",
                bool(r.is_anomaly),
                r.anomaly_score if r.anomaly_score is not None else "",
                r.outlier_type or "",
                r.template or "",
                r.message or "",
            ])
        return buf.getvalue(), "text/csv"

    @staticmethod
    def get_log_by_id(db: Session, log_id: str) -> Optional[LogRecord]:
        return db.query(LogRecord).filter(LogRecord.id == log_id).first()
