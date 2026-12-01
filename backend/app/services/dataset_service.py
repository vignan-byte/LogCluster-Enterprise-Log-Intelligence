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
        format_type: str = "auto"
    ) -> Dataset:
        dataset = Dataset(
            name=name,
            original_filename=original_filename,
            file_path=file_path,
            file_size_bytes=file_size,
            format_type=format_type,
            status=DatasetStatus.PENDING.value
        )
        db.add(dataset)
        db.commit()
        db.refresh(dataset)
        return dataset

    @classmethod
    def ingest_file(
        cls,
        db: Session,
        dataset: Dataset,
        batch_size: int = 500,
        progress_callback: Optional[Callable[[int, str], None]] = None
    ) -> Dataset:
        """
        Parses and stores records in batches with full error accounting.
        """
        if progress_callback:
            progress_callback(5, "Validating storage file")
        dataset.status = DatasetStatus.PARSING.value
        db.commit()
        
        file_path = Path(dataset.file_path)
        if not file_path.exists():
            dataset.status = DatasetStatus.ERROR.value
            dataset.error_message = f"File not found on storage: {dataset.file_path}"
            db.commit()
            return dataset

        try:
            # 1. Read first sample lines for format detection
            sample_lines = []
            with open(file_path, "r", encoding="utf-8-sig", errors="replace") as f:
                for _ in range(30):
                    line = f.readline()
                    if not line:
                        break
                    if line.strip():
                        sample_lines.append(line.lstrip("\ufeff"))
                        
            parser, detected_format = AutoDetectParser.get_parser(sample_lines)
            dataset.format_type = detected_format
            
            # 2. Parse file line by line
            total_lines = 0
            parsed_count = 0
            malformed_count = 0
            duplicate_count = 0
            malformed_details = []
            seen_hashes = set()
            records_batch = []
            
            with open(file_path, "r", encoding="utf-8-sig", errors="replace") as f:
                for line_idx, raw_line in enumerate(f, start=1):
                    total_lines += 1
                    line_str = raw_line.lstrip("\ufeff").rstrip("\r\n")
                    if not line_str.strip():
                        continue
                    
                    parsed = parser.parse_line(line_str, line_idx)
                    
                    if parsed.is_malformed:
                        malformed_count += 1
                        if len(malformed_details) < 50:
                            malformed_details.append({
                                "line": line_idx,
                                "raw": LogCleaner.redact_secrets(line_str[:120]),
                                "reason": parsed.error_reason
                            })
                    else:
                        parsed_count += 1
                    
                    # Deduplication check
                    content_hash = hash(parsed.message.strip().lower())
                    is_dup = content_hash in seen_hashes
                    if is_dup:
                        duplicate_count += 1
                    else:
                        seen_hashes.add(content_hash)
                        
                    record = LogRecord(
                        dataset_id=dataset.id,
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
                        is_duplicate=is_dup
                    )
                    records_batch.append(record)
                    
                    if len(records_batch) >= batch_size:
                        db.bulk_save_objects(records_batch)
                        db.commit()
                        records_batch.clear()
                        if progress_callback:
                            pct = min(85, 15 + int((total_lines / max(total_lines + batch_size, 1)) * 70))
                            progress_callback(pct, f"Persisted {total_lines} parsed log records")

            if records_batch:
                db.bulk_save_objects(records_batch)
                db.commit()
                records_batch.clear()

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
                format_type=fmt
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
        from app.models.versioned_results import InvestigationNote, IncidentCandidate
        db.query(LogRecord).filter(LogRecord.dataset_id == dataset_id).delete()
        db.query(MLExperiment).filter(MLExperiment.dataset_id == dataset_id).delete()
        db.query(ProcessingJob).filter(ProcessingJob.dataset_id == dataset_id).delete()
        db.query(InvestigationNote).filter(InvestigationNote.dataset_id == dataset_id).delete()
        db.query(IncidentCandidate).filter(IncidentCandidate.dataset_id == dataset_id).delete()
        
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
