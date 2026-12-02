import json
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.security import (
    assert_dataset_read_access,
    assert_dataset_write_access,
    get_current_user,
    get_optional_user,
)
from app.db.session import get_db
from app.models.log_record import LogRecord
from app.models.experiment import MLExperiment
from app.models.dataset import Dataset
from app.models.user import UserAccount
from app.schemas.anomaly import AnomalyDetectionRequest
from app.services.ml_service import MLService
from app.services.job_service import JobService, JobConflictError
from app.ml.resource_limits import validate_anomaly_request_limits, get_max_dataset_records_for_ml

router = APIRouter()


@router.post("/{dataset_id}/run")
def run_anomaly_detection(
    dataset_id: str,
    req: AnomalyDetectionRequest,
    background: bool = Query(False, description="Execute asynchronously in background"),
    user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_write_access(ds, user)
    try:
        validate_anomaly_request_limits(req)
        max_rows = get_max_dataset_records_for_ml()
        if (ds.parsed_count or 0) > max_rows:
            raise ValueError(
                f"Dataset has {ds.parsed_count} logs exceeding server limit of {max_rows} logs for anomaly detection."
            )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if background:
        try:
            job_id = JobService.submit_task(
                job_type="ANOMALY_DETECTION",
                dataset_id=dataset_id,
                payload=req.model_dump(),
            )
        except JobConflictError as e:
            raise HTTPException(status_code=409, detail=str(e))

        return JSONResponse(
            status_code=202,
            content={
                "job_id": job_id,
                "dataset_id": dataset_id,
                "status": "QUEUED",
                "message": "Anomaly detection job queued successfully.",
            },
        )

    try:
        return MLService.run_anomaly_detection(db, dataset_id, req)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Anomaly detection failed: {str(e)}")


@router.get("/{dataset_id}/top")
def get_top_anomalies(
    dataset_id: str,
    limit: int = Query(50, ge=5, le=200),
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_read_access(ds, user)
    anomalies = db.query(LogRecord).filter(
        LogRecord.dataset_id == dataset_id,
        LogRecord.is_anomaly == True,
    ).order_by(LogRecord.anomaly_score.desc()).limit(limit).all()

    exp = db.query(MLExperiment).filter(
        MLExperiment.dataset_id == dataset_id,
        MLExperiment.task_type == "ANOMALY",
        MLExperiment.is_active == True,
    ).order_by(MLExperiment.created_at.desc()).first()

    if not exp:
        exp = db.query(MLExperiment).filter(
            MLExperiment.dataset_id == dataset_id,
            MLExperiment.task_type == "ANOMALY",
        ).order_by(MLExperiment.created_at.desc()).first()

    metrics = json.loads(exp.metrics) if exp and exp.metrics else {}

    events = []
    severity_breakdown = {}
    service_breakdown = {}
    for a in anomalies:
        severity_breakdown[a.level] = severity_breakdown.get(a.level, 0) + 1
        service_breakdown[a.service] = service_breakdown.get(a.service, 0) + 1
        events.append({
            "id": a.id,
            "line_number": a.line_number,
            "timestamp": a.timestamp,
            "level": a.level,
            "service": a.service,
            "source": a.source,
            "message": a.message,
            "template": a.template,
            "anomaly_score": a.anomaly_score,
            "outlier_type": a.outlier_type or "statistical_outlier",
            "cluster_id": a.cluster_id,
            "explanation": f"Statistical outlier detected via {exp.algorithm if exp else 'model'}. Anomaly score: {round(a.anomaly_score or 0, 3)}.",
        })

    return {
        "dataset_id": dataset_id,
        "experiment_id": exp.id if exp else None,
        "algorithm": exp.algorithm if exp else "None",
        "execution_time_ms": exp.execution_time_ms if exp else 0.0,
        "total_anomalies": len(anomalies),
        "metrics": metrics,
        "severity_breakdown": severity_breakdown,
        "service_breakdown": service_breakdown,
        "items": events,
    }
