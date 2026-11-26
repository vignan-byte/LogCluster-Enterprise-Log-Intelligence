import json
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.db.session import get_db, SessionLocal
from app.models.log_record import LogRecord
from app.models.experiment import MLExperiment
from app.schemas.anomaly import AnomalyDetectionRequest, AnomalyDetectionResponse, AnomalyEventResponse
from app.services.ml_service import MLService
from app.services.job_service import JobService, JobConflictError

router = APIRouter()

@router.post("/{dataset_id}/run")
def run_anomaly_detection(
    dataset_id: str,
    req: AnomalyDetectionRequest,
    background: bool = Query(False, description="Execute asynchronously in background"),
    db: Session = Depends(get_db)
):
    if background:
        try:
            JobService.check_conflict(dataset_id, "ANOMALY_DETECTION")
        except JobConflictError as e:
            raise HTTPException(status_code=409, detail=str(e))

        def _bg_worker(progress_callback=None):
            w_db = SessionLocal()
            try:
                res = MLService.run_anomaly_detection(w_db, dataset_id, req, progress_callback=progress_callback)
                return res.model_dump()
            finally:
                w_db.close()

        job_id = JobService.submit_job(_bg_worker, job_type="ANOMALY_DETECTION", dataset_id=dataset_id)
        return JSONResponse(
            status_code=202,
            content={
                "job_id": job_id,
                "dataset_id": dataset_id,
                "status": "QUEUED",
                "message": "Anomaly detection job queued successfully."
            }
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
    db: Session = Depends(get_db)
):
    anomalies = db.query(LogRecord)\
        .filter(LogRecord.dataset_id == dataset_id, LogRecord.is_anomaly == True)\
        .order_by(LogRecord.anomaly_score.desc())\
        .limit(limit).all()
        
    exp = db.query(MLExperiment)\
        .filter(MLExperiment.dataset_id == dataset_id, MLExperiment.task_type == "ANOMALY")\
        .order_by(MLExperiment.created_at.desc()).first()
        
    metrics = json.loads(exp.metrics) if exp and exp.metrics else {}
    
    events = []
    for a in anomalies:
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
            "explanation": f"Statistical outlier detected via {exp.algorithm if exp else 'model'}. Anomaly score: {round(a.anomaly_score or 0, 3)}."
        })
        
    return {
        "dataset_id": dataset_id,
        "algorithm": exp.algorithm if exp else "None",
        "total_anomalies": len(anomalies),
        "metrics": metrics,
        "items": events
    }
