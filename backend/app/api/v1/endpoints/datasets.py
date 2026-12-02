import os
import uuid
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    assert_dataset_delete_access,
    assert_dataset_read_access,
    get_current_user,
    get_optional_user,
    require_roles,
)
from app.db.session import get_db
from app.models.dataset import Dataset
from app.models.user import UserAccount
from app.schemas.dataset import DatasetResponse, DatasetListResponse, DatasetStats
from app.services.dataset_service import DatasetService
from app.services.job_service import JobService, JobConflictError

router = APIRouter()


@router.get("", response_model=DatasetListResponse)
def list_datasets(
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    query = db.query(Dataset)
    if user is None:
        query = query.filter(Dataset.is_public_demo == True)
    elif user.role != "ADMIN":
        query = query.filter(or_(Dataset.is_public_demo == True, Dataset.owner_id == user.id))
    datasets = query.order_by(Dataset.created_at.desc()).all()
    return DatasetListResponse(
        total=len(datasets),
        items=[DatasetResponse.model_validate(d) for d in datasets]
    )


@router.get("/{dataset_id}", response_model=DatasetResponse)
def get_dataset(
    dataset_id: str,
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_read_access(dataset, user)
    return DatasetResponse.model_validate(dataset)


@router.get("/{dataset_id}/stats", response_model=DatasetStats)
def get_dataset_stats(
    dataset_id: str,
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_read_access(dataset, user)
    try:
        return DatasetService.get_stats(db, dataset_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/upload", response_model=DatasetResponse, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    file: UploadFile = File(...),
    name: Optional[str] = Form(None),
    background: bool = Form(False),
    user: UserAccount = Depends(require_roles("ANALYST", "ADMIN")),
    db: Session = Depends(get_db),
):
    original_filename = Path(file.filename or "unknown.log").name
    ext = Path(original_filename).suffix.lower()

    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext}'. Allowed: {', '.join(settings.ALLOWED_EXTENSIONS)}"
        )

    ds_name = name.strip() if name and name.strip() else Path(original_filename).stem
    saved_filename = f"{uuid.uuid4()}{ext}"
    dest_path = settings.UPLOAD_DIR / saved_filename

    total_bytes = 0
    has_non_whitespace = False
    try:
        with open(dest_path, "wb") as f:
            while chunk := await file.read(1024 * 1024):
                total_bytes += len(chunk)
                if not has_non_whitespace and chunk.decode("utf-8-sig", errors="replace").strip():
                    has_non_whitespace = True
                if total_bytes > settings.MAX_UPLOAD_SIZE_BYTES:
                    f.close()
                    dest_path.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)} MB"
                    )
                f.write(chunk)
    except HTTPException:
        raise
    except Exception as e:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"File upload failed: {str(e)}")

    if total_bytes == 0 or not has_non_whitespace:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty or contains only whitespace.",
        )

    dataset = DatasetService.create_dataset_record(
        db=db,
        name=ds_name,
        original_filename=original_filename,
        file_path=str(dest_path),
        file_size=total_bytes,
        owner_id=user.id,
        is_public_demo=False,
    )

    if background:
        try:
            JobService.submit_task(
                job_type="DATASET_INGESTION",
                dataset_id=dataset.id,
                payload={"batch_size": 500},
            )
        except JobConflictError as e:
            raise HTTPException(status_code=409, detail=str(e))
        return DatasetResponse.model_validate(dataset)

    dataset = DatasetService.ingest_file(db, dataset)
    return DatasetResponse.model_validate(dataset)


@router.post("/seed-samples", response_model=List[DatasetResponse])
def seed_sample_datasets(
    user: UserAccount = Depends(require_roles("ANALYST", "ADMIN")),
    db: Session = Depends(get_db),
):
    if user.role != "ADMIN" and not settings.LOGCLUSTER_DEMO_MODE:
        raise HTTPException(status_code=403, detail="Only administrators may seed sample datasets")
    datasets = DatasetService.seed_sample_datasets(db)
    return [DatasetResponse.model_validate(d) for d in datasets]


@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(
    dataset_id: str,
    user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    assert_dataset_delete_access(dataset, user)
    success = DatasetService.delete_dataset(db, dataset_id)
    if not success:
        raise HTTPException(status_code=404, detail="Dataset not found")
    return None
