import os
import uuid
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlalchemy.orm import Session

from app.db.session import get_db, SessionLocal
from app.core.config import settings
from app.models.dataset import Dataset
from app.schemas.dataset import DatasetResponse, DatasetListResponse, DatasetStats
from app.services.dataset_service import DatasetService
from app.services.job_service import JobService

router = APIRouter()

@router.get("", response_model=DatasetListResponse)
def list_datasets(db: Session = Depends(get_db)):
    datasets = db.query(Dataset).order_by(Dataset.created_at.desc()).all()
    return DatasetListResponse(
        total=len(datasets),
        items=[DatasetResponse.model_validate(d) for d in datasets]
    )

@router.get("/{dataset_id}", response_model=DatasetResponse)
def get_dataset(dataset_id: str, db: Session = Depends(get_db)):
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    return DatasetResponse.model_validate(dataset)

@router.get("/{dataset_id}/stats", response_model=DatasetStats)
def get_dataset_stats(dataset_id: str, db: Session = Depends(get_db)):
    try:
        return DatasetService.get_stats(db, dataset_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/upload", response_model=DatasetResponse, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    file: UploadFile = File(...),
    name: Optional[str] = Form(None),
    background: bool = Form(False),
    db: Session = Depends(get_db)
):
    original_filename = file.filename or "unknown.log"
    ext = Path(original_filename).suffix.lower()
    
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext}'. Allowed: {', '.join(settings.ALLOWED_EXTENSIONS)}"
        )
        
    ds_name = name.strip() if name and name.strip() else Path(original_filename).stem
    
    # Store with secure randomized UUID filename
    saved_filename = f"{uuid.uuid4()}{ext}"
    dest_path = settings.UPLOAD_DIR / saved_filename
    
    total_bytes = 0
    try:
        with open(dest_path, "wb") as f:
            while chunk := await file.read(1024 * 1024):  # 1MB chunks
                total_bytes += len(chunk)
                if total_bytes > settings.MAX_UPLOAD_SIZE_BYTES:
                    f.close()
                    dest_path.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_BYTES // (1024*1024)} MB"
                    )
                f.write(chunk)
    except HTTPException:
        raise
    except Exception as e:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"File upload failed: {str(e)}")

    # Create dataset record
    dataset = DatasetService.create_dataset_record(
        db=db,
        name=ds_name,
        original_filename=original_filename,
        file_path=str(dest_path),
        file_size=total_bytes
    )
    
    if background:
        def _bg_ingest(progress_callback=None):
            w_db = SessionLocal()
            try:
                ds = w_db.query(Dataset).filter(Dataset.id == dataset.id).first()
                if ds:
                    DatasetService.ingest_file(w_db, ds, progress_callback=progress_callback)
            finally:
                w_db.close()

        JobService.submit_job(_bg_ingest, job_type="DATASET_INGESTION", dataset_id=dataset.id)
        return DatasetResponse.model_validate(dataset)

    # Synchronously parse for immediate availability
    dataset = DatasetService.ingest_file(db, dataset)
    return DatasetResponse.model_validate(dataset)

@router.post("/seed-samples", response_model=List[DatasetResponse])
def seed_sample_datasets(db: Session = Depends(get_db)):
    datasets = DatasetService.seed_sample_datasets(db)
    return [DatasetResponse.model_validate(d) for d in datasets]

@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(dataset_id: str, db: Session = Depends(get_db)):
    success = DatasetService.delete_dataset(db, dataset_id)
    if not success:
        raise HTTPException(status_code=404, detail="Dataset not found")
    return None
