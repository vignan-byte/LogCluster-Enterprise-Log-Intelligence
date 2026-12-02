import importlib.util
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
from app.models.dataset import Dataset
from app.models.user import UserAccount
from app.schemas.visualization import VisualizationRequest, VisualizationResponse, VisualizationPoint
from app.services.ml_service import MLService
from app.services.job_service import JobService, JobConflictError
from app.ml.resource_limits import validate_visualization_request_limits, get_max_dataset_records_for_ml

router = APIRouter()


def is_umap_available() -> bool:
    return importlib.util.find_spec("umap") is not None


@router.post("/{dataset_id}/run")
def run_visualization(
    dataset_id: str,
    req: VisualizationRequest,
    background: bool = Query(False, description="Execute asynchronously in background"),
    user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_write_access(ds, user)

    if req.method.lower() == "umap" and not is_umap_available():
        raise HTTPException(
            status_code=400,
            detail=(
                "UMAP dimensionality reduction is unavailable in this environment because optional "
                "'umap-learn' / 'numba' dependencies exceed Render Free 512 MB runtime limits. Choose SVD, PCA, or t-SNE."
            ),
        )

    try:
        effective_limit = validate_visualization_request_limits(req)
        max_rows = get_max_dataset_records_for_ml()
        if (ds.parsed_count or 0) > max_rows:
            raise ValueError(
                f"Dataset has {ds.parsed_count} logs exceeding server limit of {max_rows} logs for visualization."
            )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if background:
        payload = req.model_dump()
        payload["sample_limit"] = effective_limit
        try:
            job_id = JobService.submit_task(
                job_type="VISUALIZATION",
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
                "message": "Dimensionality reduction job queued successfully.",
            },
        )

    try:
        return MLService.run_visualization(db, dataset_id, req)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Visualization execution failed: {str(e)}")


@router.get("/{dataset_id}", response_model=VisualizationResponse)
def get_visualization(
    dataset_id: str,
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_read_access(ds, user)
    records = db.query(LogRecord).filter(
        LogRecord.dataset_id == dataset_id,
        LogRecord.coord_x.isnot(None),
    ).order_by(LogRecord.line_number.asc()).limit(2000).all()

    if records:
        points = [
            VisualizationPoint(
                id=r.id,
                line_number=r.line_number,
                x=round(r.coord_x, 4),
                y=round(r.coord_y, 4),
                cluster_id=r.cluster_id,
                is_anomaly=r.is_anomaly,
                anomaly_score=r.anomaly_score,
                level=r.level,
                service=r.service,
                message_preview=r.message[:80],
                timestamp=r.timestamp,
            )
            for r in records
        ]
        return VisualizationResponse(
            dataset_id=dataset_id,
            method=records[0].reduction_method or "svd",
            total_points=len(points),
            execution_time_ms=0.0,
            points=points,
            method_note="Cached 2D projections retrieved from database.",
        )

    try:
        return MLService.run_visualization(db, dataset_id, VisualizationRequest(method="svd"))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Could not generate initial visualization: {str(e)}")
