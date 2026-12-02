import json
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import func

from typing import Optional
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
from app.ml.clustering.cluster_namer import generate_descriptive_cluster_name
from app.schemas.clustering import (
    ClusteringRequest,
    ElbowCurveResponse,
    KDistanceCurveResponse,
)
from app.services.ml_service import MLService
from app.services.job_service import JobService, JobConflictError
from app.ml.resource_limits import validate_clustering_request_limits, get_max_dataset_records_for_ml

router = APIRouter()


@router.post("/{dataset_id}/run")
def run_clustering(
    dataset_id: str,
    req: ClusteringRequest,
    background: bool = Query(False, description="Execute asynchronously in background"),
    user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_write_access(ds, user)
    try:
        effective_limit = validate_clustering_request_limits(req)
        max_rows = get_max_dataset_records_for_ml()
        if (ds.parsed_count or 0) > max_rows:
            raise ValueError(
                f"Dataset has {ds.parsed_count} logs exceeding server limit of {max_rows} logs for clustering."
            )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if background:
        payload = req.model_dump()
        payload["sample_limit"] = effective_limit
        try:
            job_id = JobService.submit_task(
                job_type="CLUSTERING",
                dataset_id=dataset_id,
                payload=payload,
            )
        except JobConflictError as e:
            raise HTTPException(status_code=409, detail=str(e))

        return JSONResponse(
            status_code=202,
            content={
                "job_id": job_id,
                "dataset_id": dataset_id,
                "status": "QUEUED",
                "message": "Clustering job queued successfully.",
            },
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
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_read_access(ds, user)
    try:
        return MLService.compute_elbow(db, dataset_id, k_min=k_min, k_max=k_max)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Elbow computation failed: {str(e)}")


@router.get("/{dataset_id}/k-distance", response_model=KDistanceCurveResponse)
def get_k_distance_curve(
    dataset_id: str,
    k: int = Query(4, ge=2, le=50),
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_read_access(ds, user)
    try:
        return MLService.compute_k_distance(db, dataset_id, k=k)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"K-distance computation failed: {str(e)}")


@router.get("/{dataset_id}/latest")
def get_latest_clustering(
    dataset_id: str,
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_read_access(ds, user)
    exp = db.query(MLExperiment).filter(
        MLExperiment.dataset_id == dataset_id,
        MLExperiment.task_type == "CLUSTERING",
        MLExperiment.is_active == True,
    ).order_by(MLExperiment.created_at.desc()).first()

    if not exp:
        exp = db.query(MLExperiment).filter(
            MLExperiment.dataset_id == dataset_id,
            MLExperiment.task_type == "CLUSTERING",
        ).order_by(MLExperiment.created_at.desc()).first()

    if not exp:
        return {"status": "none", "message": "No clustering experiment has been executed yet for this dataset."}

    metrics = json.loads(exp.metrics) if exp.metrics else {}
    params = json.loads(exp.parameters) if exp.parameters else {}
    stored_summaries = {
        s["cluster_id"]: s
        for s in metrics.get("cluster_summaries", [])
        if isinstance(s, dict) and "cluster_id" in s
    }

    cluster_counts = db.query(LogRecord.cluster_id, func.count(LogRecord.id)).filter(
        LogRecord.dataset_id == dataset_id,
        LogRecord.cluster_id.isnot(None),
    ).group_by(LogRecord.cluster_id).all()

    total_logs = db.query(func.count(LogRecord.id)).filter(LogRecord.dataset_id == dataset_id).scalar() or 1

    summaries = []
    for cid, cnt in cluster_counts:
        if cid in stored_summaries:
            s = dict(stored_summaries[cid])
            s["size"] = cnt
            s["percentage"] = round(cnt / total_logs * 100, 2)
            summaries.append(s)
            continue

        rep_record = db.query(LogRecord).filter(
            LogRecord.dataset_id == dataset_id,
            LogRecord.cluster_id == cid,
        ).first()
        tmpl = (rep_record.template if rep_record else "") or ""
        dom_svc = rep_record.service if rep_record else "unknown"
        dom_lvl = rep_record.level if rep_record else "INFO"
        desc_name = (
            "Noise Points"
            if cid == -1
            else generate_descriptive_cluster_name(
                cluster_id=cid,
                dominant_service=dom_svc,
                top_terms=[],
                representative_template=tmpl,
                dominant_level=dom_lvl,
            )
        )
        summaries.append({
            "cluster_id": cid,
            "name": desc_name,
            "size": cnt,
            "percentage": round(cnt / total_logs * 100, 2),
            "representative_template": tmpl,
            "top_terms": [],
            "sample_message": rep_record.message[:150] if rep_record else "",
            "dominant_level": dom_lvl,
            "dominant_service": dom_svc,
        })

    # Avoid duplicating huge cluster_summaries inside metrics dict response
    clean_metrics = {k: v for k, v in metrics.items() if k != "cluster_summaries"}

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
        "metrics": clean_metrics,
        "execution_time_ms": exp.execution_time_ms,
        "cluster_summaries": sorted(summaries, key=lambda x: x["size"], reverse=True),
    }
