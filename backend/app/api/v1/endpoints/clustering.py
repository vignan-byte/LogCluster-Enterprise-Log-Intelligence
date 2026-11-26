import json
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.db.session import get_db, SessionLocal
from app.models.log_record import LogRecord
from app.models.experiment import MLExperiment
from app.schemas.clustering import (
    ClusteringRequest,
    ClusteringResponse,
    ElbowCurveResponse,
    KDistanceCurveResponse
)
from app.services.ml_service import MLService
from app.services.job_service import JobService, JobConflictError

router = APIRouter()

@router.post("/{dataset_id}/run")
def run_clustering(
    dataset_id: str,
    req: ClusteringRequest,
    background: bool = Query(False, description="Execute asynchronously in background"),
    db: Session = Depends(get_db)
):
    if background:
        try:
            JobService.check_conflict(dataset_id, "CLUSTERING")
        except JobConflictError as e:
            raise HTTPException(status_code=409, detail=str(e))

        def _bg_worker(progress_callback=None):
            w_db = SessionLocal()
            try:
                res = MLService.run_clustering(w_db, dataset_id, req, progress_callback=progress_callback)
                return res.model_dump()
            finally:
                w_db.close()

        job_id = JobService.submit_job(_bg_worker, job_type="CLUSTERING", dataset_id=dataset_id)
        return JSONResponse(
            status_code=202,
            content={
                "job_id": job_id,
                "dataset_id": dataset_id,
                "status": "QUEUED",
                "message": "Clustering job queued successfully."
            }
        )

    try:
        return MLService.run_clustering(db, dataset_id, req)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Clustering execution failed: {str(e)}")

@router.get("/{dataset_id}/elbow", response_model=ElbowCurveResponse)
def get_elbow_curve(
    dataset_id: str,
    k_min: int = Query(2, ge=2, le=5),
    k_max: int = Query(8, ge=4, le=15),
    db: Session = Depends(get_db)
):
    try:
        return MLService.compute_elbow(db, dataset_id, k_min=k_min, k_max=k_max)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Elbow computation failed: {str(e)}")

@router.get("/{dataset_id}/k-distance", response_model=KDistanceCurveResponse)
def get_k_distance_curve(
    dataset_id: str,
    k: int = Query(4, ge=2, le=50),
    db: Session = Depends(get_db)
):
    try:
        return MLService.compute_k_distance(db, dataset_id, k=k)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"K-distance computation failed: {str(e)}")

@router.get("/{dataset_id}/latest")
def get_latest_clustering(dataset_id: str, db: Session = Depends(get_db)):
    exp = db.query(MLExperiment)\
        .filter(MLExperiment.dataset_id == dataset_id, MLExperiment.task_type == "CLUSTERING", MLExperiment.is_active == True)\
        .order_by(MLExperiment.created_at.desc()).first()
        
    if not exp:
        # Fallback to any latest clustering experiment
        exp = db.query(MLExperiment)\
            .filter(MLExperiment.dataset_id == dataset_id, MLExperiment.task_type == "CLUSTERING")\
            .order_by(MLExperiment.created_at.desc()).first()

    if not exp:
        return {"status": "none", "message": "No clustering experiment has been executed yet for this dataset."}
        
    # Get cluster sizes from DB
    cluster_counts = db.query(LogRecord.cluster_id, func.count(LogRecord.id))\
        .filter(LogRecord.dataset_id == dataset_id, LogRecord.cluster_id.isnot(None))\
        .group_by(LogRecord.cluster_id).all()
        
    total_logs = db.query(func.count(LogRecord.id)).filter(LogRecord.dataset_id == dataset_id).scalar() or 1
    
    summaries = []
    for cid, cnt in cluster_counts:
        rep_record = db.query(LogRecord)\
            .filter(LogRecord.dataset_id == dataset_id, LogRecord.cluster_id == cid)\
            .first()
            
        summaries.append({
            "cluster_id": cid,
            "name": f"Cluster {cid}" if cid != -1 else "Noise Points",
            "size": cnt,
            "percentage": round(cnt / total_logs * 100, 2),
            "representative_template": rep_record.template if rep_record else "",
            "sample_message": rep_record.message[:150] if rep_record else "",
            "dominant_level": rep_record.level if rep_record else "INFO",
            "dominant_service": rep_record.service if rep_record else "unknown"
        })
        
    metrics = json.loads(exp.metrics) if exp.metrics else {}
    params = json.loads(exp.parameters) if exp.parameters else {}

    return {
        "status": "ready",
        "experiment_id": exp.id,
        "algorithm": exp.algorithm,
        "is_active": exp.is_active,
        "is_approximate": exp.is_approximate,
        "evaluated_samples": exp.evaluated_samples,
        "sample_size": exp.sample_size,
        "sampling_ratio": exp.sampling_ratio,
        "parameters": params,
        "metrics": metrics,
        "execution_time_ms": exp.execution_time_ms,
        "cluster_summaries": sorted(summaries, key=lambda x: x["size"], reverse=True)
    }
