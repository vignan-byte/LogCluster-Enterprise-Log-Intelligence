import os
import uuid
import json
from pathlib import Path
from datetime import datetime
from typing import List, Optional, Tuple, Dict, Any, Callable
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.config import settings
from app.models.dataset import Dataset, DatasetStatus
from app.models.log_record import LogRecord
from app.models.experiment import MLExperiment
from app.ml.preprocessing.parser import AutoDetectParser, BaseLogParser
from app.ml.preprocessing.cleaner import LogCleaner
from app.schemas.dataset import DatasetStats
from app.services.sample_generator import (
    generate_synthetic_auth_logs,
    generate_synthetic_ecommerce_json,
    generate_synthetic_nginx_access
)

class DatasetService:
    @staticmethod
    def create_dataset_record(
        db: Session,
        name: str,
        original_filename: str,
        file_path: str,
        file_size: int,
        format_type: str = "auto",
        owner_id: Optional[str] = None,
        is_public_demo: bool = False,
    ) -> Dataset:
        dataset = Dataset(
            name=name,
            original_filename=original_filename,
            file_path=file_path,
            file_size_bytes=file_size,
            format_type=format_type,
            owner_id=owner_id,
            is_public_demo=is_public_demo,
            status=DatasetStatus.PENDING.value
        )
        db.add(dataset)
        db.commit()
        db.refresh(dataset)
        return dataset

    @classmethod
    def _build_record_from_parsed(
        cls,
        dataset_id: str,
        line_idx: int,
        parsed: Any,
        seen_hashes: set,
    ) -> tuple[LogRecord, bool, bool]:
        is_malformed = bool(parsed.is_malformed)
        content_hash = hash((parsed.message or "").strip().lower())
        is_dup = content_hash in seen_hashes
        if not is_dup:
            seen_hashes.add(content_hash)
        record = LogRecord(
            dataset_id=dataset_id,
            line_number=line_idx,
            raw_text=parsed.raw_text,
            cleaned_text=parsed.cleaned_text,
            template=parsed.template,
            timestamp=parsed.timestamp,
            timestamp_str=parsed.timestamp_str,
            level=parsed.level,
            source=parsed.source,
            service=parsed.service,
            message=parsed.message,
            is_duplicate=is_dup,
        )
        return record, is_malformed, is_dup

    @staticmethod
    def _is_csv_header_row(row: List[str]) -> bool:
        header_tokens = {
            "timestamp", "time", "date", "datetime", "@timestamp", "ts",
            "level", "severity", "log_level", "status",
            "service", "service_name", "app", "component", "source", "host",
            "message", "msg", "log", "event",
        }
        normalized = [c.strip().lower() for c in row if c.strip()]
        return len(normalized) >= 2 and sum(1 for c in normalized if c in header_tokens) >= 2

    @classmethod
    def ingest_file(
        cls,
        db: Session,
        dataset: Dataset,
        batch_size: int = 500,
        progress_callback: Optional[Callable[[int, str], None]] = None
    ) -> Dataset:
        """
        Parses and stores records in batches with full format awareness (LOG, TXT, CSV, JSON array/object, JSONL)
        and accurate malformed/duplicate accounting.
        """
        from app.ml.preprocessing.parser import CSVLogParser, JSONLogParser
        import csv as py_csv
        import io as py_io

        if progress_callback:
            progress_callback(5, "Validating storage file")
        dataset.status = DatasetStatus.PARSING.value
        db.commit()

        file_path = Path(dataset.file_path)
        if not file_path.exists():
            dataset.status = DatasetStatus.ERROR.value
            dataset.error_message = "File not found on storage"
            db.commit()
            return dataset

        try:
            raw_content = file_path.read_text(encoding="utf-8-sig", errors="replace")
            stripped_content = raw_content.lstrip("\ufeff").strip()
            if not stripped_content:
                dataset.status = DatasetStatus.ERROR.value
                dataset.error_message = "File is empty or contains only whitespace."
                db.commit()
                return dataset

            ext = Path(dataset.original_filename or str(file_path)).suffix.lower()
            sample_lines = [ln.lstrip("\ufeff") for ln in stripped_content.splitlines()[:30] if ln.strip()]

            total_lines = 0
            parsed_count = 0
            malformed_count = 0
            duplicate_count = 0
            malformed_details: List[Dict[str, Any]] = []
            seen_hashes: set = set()
            records_batch: List[LogRecord] = []
            detected_format = "standard"

            def flush_batch(force: bool = False):
                if len(records_batch) >= batch_size or (force and records_batch):
                    db.bulk_save_objects(records_batch)
                    db.commit()
                    records_batch.clear()
                    if progress_callback and not force:
                        pct = min(85, 15 + int((total_lines / max(total_lines + batch_size, 1)) * 70))
                        progress_callback(pct, f"Persisted {total_lines} parsed log records")

            # 1. Whole-document JSON array / wrapper / object handling
            json_doc_items: Optional[List[Any]] = None
            if ext == ".json" or stripped_content.startswith("["):
                try:
                    loaded = json.loads(stripped_content)
                    if isinstance(loaded, list):
                        json_doc_items = loaded
                    elif isinstance(loaded, dict):
                        for container_key in ("logs", "records", "events", "items"):
                            if isinstance(loaded.get(container_key), list):
                                json_doc_items = loaded[container_key]
                                break
                        if json_doc_items is None:
                            json_doc_items = [loaded]
                    detected_format = "json"
                except json.JSONDecodeError:
                    if ext == ".json":
                        # Fall back to NDJSON line parsing with strict JSONLogParser so malformed lines are counted
                        detected_format = "json"
                        json_parser = JSONLogParser()
                        for line_idx, raw_line in enumerate(stripped_content.splitlines(), start=1):
                            line_str = raw_line.lstrip("\ufeff").strip()
                            if not line_str:
                                continue
                            total_lines += 1
                            parsed = json_parser.parse_line(line_str, line_idx)
                            rec, is_mal, is_dup = cls._build_record_from_parsed(dataset.id, line_idx, parsed, seen_hashes)
                            if is_mal:
                                malformed_count += 1
                                if len(malformed_details) < 50:
                                    malformed_details.append({
                                        "line": line_idx,
                                        "raw": LogCleaner.redact_secrets(line_str[:120]),
                                        "reason": parsed.error_reason,
                                    })
                            else:
                                parsed_count += 1
                            if is_dup:
                                duplicate_count += 1
                            records_batch.append(rec)
                            flush_batch(False)
                        flush_batch(True)
                        json_doc_items = []

            if json_doc_items is not None and len(json_doc_items) > 0:
                json_parser = JSONLogParser()
                for idx, item in enumerate(json_doc_items, start=1):
                    total_lines += 1
                    item_str = json.dumps(item) if isinstance(item, dict) else str(item)
                    parsed = json_parser.parse_line(item_str, idx)
                    rec, is_mal, is_dup = cls._build_record_from_parsed(dataset.id, idx, parsed, seen_hashes)
                    if is_mal:
                        malformed_count += 1
                        if len(malformed_details) < 50:
                            malformed_details.append({
                                "line": idx,
                                "raw": LogCleaner.redact_secrets(item_str[:120]),
                                "reason": parsed.error_reason,
                            })
                    else:
                        parsed_count += 1
                    if is_dup:
                        duplicate_count += 1
                    records_batch.append(rec)
                    flush_batch(False)
                flush_batch(True)

            elif json_doc_items is None:
                parser, detected_format = AutoDetectParser.get_parser(sample_lines)
                if ext == ".csv":
                    detected_format = "csv"
                    if not isinstance(parser, CSVLogParser):
                        parser = CSVLogParser()
                elif ext == ".jsonl":
                    detected_format = "json"
                    if not isinstance(parser, JSONLogParser):
                        parser = JSONLogParser()

                lines_iter = stripped_content.splitlines()
                start_data_idx = 1
                if detected_format == "csv" and lines_iter:
                    try:
                        first_row = next(py_csv.reader(py_io.StringIO(lines_iter[0])))
                        if cls._is_csv_header_row(first_row):
                            parser = CSVLogParser(header=first_row)
                            lines_iter = lines_iter[1:]
                            start_data_idx = 1
                    except Exception:
                        pass

                for offset_idx, raw_line in enumerate(lines_iter, start=start_data_idx):
                    line_str = raw_line.lstrip("\ufeff").rstrip("\r\n")
                    if not line_str.strip():
                        continue
                    total_lines += 1
                    parsed = parser.parse_line(line_str, offset_idx)
                    rec, is_mal, is_dup = cls._build_record_from_parsed(dataset.id, offset_idx, parsed, seen_hashes)
                    if is_mal:
                        malformed_count += 1
                        if len(malformed_details) < 50:
                            malformed_details.append({
                                "line": offset_idx,
                                "raw": LogCleaner.redact_secrets(line_str[:120]),
                                "reason": parsed.error_reason,
                            })
                    else:
                        parsed_count += 1
                    if is_dup:
                        duplicate_count += 1
                    records_batch.append(rec)
                    flush_batch(False)
                flush_batch(True)

            dataset.format_type = detected_format
            dataset.total_lines = total_lines
            dataset.parsed_count = parsed_count
            dataset.malformed_count = malformed_count
            dataset.duplicate_count = duplicate_count
            dataset.status = DatasetStatus.READY.value
            dataset.parsing_metadata = json.dumps({
                "detected_format": detected_format,
                "malformed_samples": malformed_details
            })
            db.commit()
            db.refresh(dataset)
            if progress_callback:
                try:
                    progress_callback(100, "Dataset ingestion completed")
                except Exception:
                    pass
            return dataset

        except Exception as e:
            db.rollback()
            dataset.status = DatasetStatus.ERROR.value
            dataset.error_message = f"Ingestion error: {str(e)}"
            db.commit()
            return dataset

    @classmethod
    def seed_sample_datasets(cls, db: Session) -> List[Dataset]:
        """
        Seeds standard synthetic datasets if they don't already exist.
        """
        samples_info = [
            (
                "Synthetic Auth Service Logs",
                "synthetic_auth_service.log",
                generate_synthetic_auth_logs(1000),
                "standard"
            ),
            (
                "Synthetic E-Commerce Microservices",
                "synthetic_ecommerce_api.jsonl",
                generate_synthetic_ecommerce_json(900),
                "json"
            ),
            (
                "Synthetic Nginx Access Logs",
                "synthetic_nginx_access.log",
                generate_synthetic_nginx_access(1100),
                "nginx_apache"
            )
        ]
        
        created_datasets = []
        for name, filename, content, fmt in samples_info:
            existing = db.query(Dataset).filter(Dataset.name == name).first()
            if existing:
                created_datasets.append(existing)
                continue
                
            dest_path = settings.SAMPLE_DIR / filename
            with open(dest_path, "w", encoding="utf-8") as f:
                f.write(content)
                
            file_size = dest_path.stat().st_size
            dataset = cls.create_dataset_record(
                db=db,
                name=name,
                original_filename=filename,
                file_path=str(dest_path),
                file_size=file_size,
                format_type=fmt,
                owner_id=None,
                is_public_demo=True,
            )
            dataset = cls.ingest_file(db, dataset)
            created_datasets.append(dataset)
            
        return created_datasets

    @staticmethod
    def get_stats(db: Session, dataset_id: str) -> DatasetStats:
        dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if not dataset:
            raise ValueError("Dataset not found")
            
        total_logs = db.query(func.count(LogRecord.id)).filter(LogRecord.dataset_id == dataset_id).scalar() or 0
        
        # Level distribution
        level_rows = db.query(LogRecord.level, func.count(LogRecord.id))\
            .filter(LogRecord.dataset_id == dataset_id)\
            .group_by(LogRecord.level).all()
        level_counts = {lvl: count for lvl, count in level_rows}
        
        # Service distribution
        service_rows = db.query(LogRecord.service, func.count(LogRecord.id))\
            .filter(LogRecord.dataset_id == dataset_id)\
            .group_by(LogRecord.service)\
            .order_by(func.count(LogRecord.id).desc())\
            .limit(10).all()
        service_counts = {svc: count for svc, count in service_rows}

        # Source distribution
        source_rows = db.query(LogRecord.source, func.count(LogRecord.id))\
            .filter(LogRecord.dataset_id == dataset_id)\
            .group_by(LogRecord.source)\
            .order_by(func.count(LogRecord.id).desc())\
            .limit(10).all()
        source_counts = {src: count for src, count in source_rows}
        
        # Cluster count
        cluster_count = db.query(func.count(func.distinct(LogRecord.cluster_id)))\
            .filter(LogRecord.dataset_id == dataset_id, LogRecord.cluster_id.isnot(None), LogRecord.cluster_id >= 0)\
            .scalar() or 0
            
        # Anomaly count
        anomaly_count = db.query(func.count(LogRecord.id))\
            .filter(LogRecord.dataset_id == dataset_id, LogRecord.is_anomaly == True)\
            .scalar() or 0
            
        anomaly_pct = round((anomaly_count / total_logs * 100), 2) if total_logs > 0 else 0.0

        # Timestamps
        earliest = db.query(func.min(LogRecord.timestamp))\
            .filter(LogRecord.dataset_id == dataset_id).scalar()
        latest = db.query(func.max(LogRecord.timestamp))\
            .filter(LogRecord.dataset_id == dataset_id).scalar()
            
        return DatasetStats(
            dataset_id=dataset_id,
            total_logs=total_logs,
            level_counts=level_counts,
            service_counts=service_counts,
            source_counts=source_counts,
            cluster_count=cluster_count,
            anomaly_count=anomaly_count,
            anomaly_percentage=anomaly_pct,
            earliest_timestamp=earliest,
            latest_timestamp=latest
        )

    @staticmethod
    def delete_dataset(db: Session, dataset_id: str) -> bool:
        dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if not dataset:
            return False
            
        # Delete associated records, experiments, jobs, and investigation artifacts
        from app.models.job import ProcessingJob
        from app.models.baseline import BehaviorBaseline
        from app.models.versioned_results import (
            InvestigationNote, IncidentCandidate, ClusterAssignment, AnomalyResult, ProjectionResult
        )
        from app.services.behavior_service import BehaviorService
        db.query(ClusterAssignment).filter(ClusterAssignment.dataset_id == dataset_id).delete()
        db.query(AnomalyResult).filter(AnomalyResult.dataset_id == dataset_id).delete()
        db.query(ProjectionResult).filter(ProjectionResult.dataset_id == dataset_id).delete()
        db.query(LogRecord).filter(LogRecord.dataset_id == dataset_id).delete()
        db.query(MLExperiment).filter(MLExperiment.dataset_id == dataset_id).delete()
        db.query(ProcessingJob).filter(ProcessingJob.dataset_id == dataset_id).delete()
        db.query(InvestigationNote).filter(InvestigationNote.dataset_id == dataset_id).delete()
        db.query(IncidentCandidate).filter(IncidentCandidate.dataset_id == dataset_id).delete()
        db.query(BehaviorBaseline).filter(BehaviorBaseline.dataset_id == dataset_id).delete()
        BehaviorService.clear_cache(dataset_id)
        
        # Remove file from disk safely if inside uploads dir
        try:
            fp = Path(dataset.file_path)
            if fp.exists() and settings.UPLOAD_DIR in fp.parents:
                fp.unlink()
        except:
            pass
            
        db.delete(dataset)
        db.commit()
        return True
