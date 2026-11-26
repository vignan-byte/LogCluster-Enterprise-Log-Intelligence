from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.db.session import get_db, SessionLocal
from app.models.log_record import LogRecord
from app.schemas.visualization import VisualizationRequest, VisualizationResponse, VisualizationPoint
from app.services.ml_service import MLService
from app.services.job_service import JobService, JobConflictError

router = APIRouter()

@router.post("/{dataset_id}/run")
def run_visualization(
    dataset_id: str,
    req: VisualizationRequest,
    background: bool = Query(False, description="Execute asynchronously in background"),
    db: Session = Depends(get_db)
):
    if background:
        try:
            JobService.check_conflict(dataset_id, "VISUALIZATION")
        except JobConflictError as e:
            raise HTTPException(status_code=409, detail=str(e))

        def _bg_worker(progress_callback=None):
            w_db = SessionLocal()
            try:
                res = MLService.run_visualization(w_db, dataset_id, req, progress_callback=progress_callback)
                return res.model_dump()
            finally:
                w_db.close()

        job_id = JobService.submit_job(_bg_worker, job_type="VISUALIZATION", dataset_id=dataset_id)
        return JSONResponse(
            status_code=202,
            content={
                "job_id": job_id,
                "dataset_id": dataset_id,
                "status": "QUEUED",
                "message": "Dimensionality reduction job queued successfully."
            }
        )

    try:
        return MLService.run_visualization(db, dataset_id, req)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Visualization execution failed: {str(e)}")

@router.get("/{dataset_id}", response_model=VisualizationResponse)
def get_visualization(dataset_id: str, db: Session = Depends(get_db)):
    # Check if records already have 2D coordinates saved
    records = db.query(LogRecord)\
        .filter(LogRecord.dataset_id == dataset_id, LogRecord.coord_x.isnot(None))\
        .order_by(LogRecord.line_number.asc())\
        .limit(2000).all()
        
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
                timestamp=r.timestamp
            )
            for r in records
        ]
        return VisualizationResponse(
            dataset_id=dataset_id,
            method=records[0].reduction_method or "svd",
            total_points=len(points),
            execution_time_ms=0.0,
            points=points,
            method_note="Cached 2D projections retrieved from database."
        )
        
    # If not already projected, run default TruncatedSVD
    try:
        return MLService.run_visualization(db, dataset_id, VisualizationRequest(method="svd"))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Could not generate initial visualization: {str(e)}")
