from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session
from typing import List, Optional

from app.core.security import (
    assert_dataset_read_access,
    assert_dataset_write_access,
    get_current_user,
    get_optional_user,
)
from app.db.session import get_db
from app.models.dataset import Dataset
from app.models.user import UserAccount
from app.services.job_service import JobService, JobConflictError
from app.schemas.job import JobResponse

router = APIRouter()


def _check_job_dataset_access(db: Session, job: dict, user: Optional[UserAccount], write: bool = False):
    ds_id = job.get("dataset_id")
    if not ds_id or ds_id == "system":
        if write and (not user or user.role not in ("ANALYST", "ADMIN")):
            raise HTTPException(status_code=403, detail="Insufficient permissions for system job action")
        return
    ds = db.query(Dataset).filter(Dataset.id == ds_id).first()
    if not ds:
        if write and user and user.role == "ADMIN":
            return
        return
    if write:
        assert_dataset_write_access(ds, user)
    else:
        assert_dataset_read_access(ds, user)


@router.get("/{job_id}", response_model=JobResponse)
def get_job_status(
    job_id: str,
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    job = JobService.get_job_status(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    _check_job_dataset_access(db, job, user, write=False)
    return JobResponse(**job)


@router.post("/{job_id}/cancel")
def cancel_job(
    job_id: str,
    user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = JobService.get_job_status(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    _check_job_dataset_access(db, job, user, write=True)

    success = JobService.cancel_job(job_id)
    if not success:
        job = JobService.get_job_status(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        return {"job_id": job_id, "status": job["status"], "message": "Job cannot be cancelled in its current state."}
    return {"job_id": job_id, "status": "CANCELLED", "message": "Job cancellation initiated successfully."}


@router.post("/{job_id}/retry")
def retry_job(
    job_id: str,
    user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = JobService.get_job_status(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    _check_job_dataset_access(db, job, user, write=True)

    try:
        new_job_id = JobService.retry_job(job_id)
        return JSONResponse(
            status_code=202,
            content={
                "job_id": new_job_id,
                "retried_from_job_id": job_id,
                "status": "QUEUED",
                "message": "Job re-queued successfully.",
            },
        )
    except JobConflictError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("", response_model=List[JobResponse])
def list_jobs(
    dataset_id: Optional[str] = Query(None, description="Filter jobs by dataset ID"),
    limit: int = Query(50, ge=1, le=200),
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    if dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if ds:
            assert_dataset_read_access(ds, user)
    jobs = JobService.list_jobs(dataset_id=dataset_id, limit=limit)
    if user and user.role == "ADMIN":
        return [JobResponse(**j) for j in jobs]
    allowed_q = db.query(Dataset.id)
    if user is None:
        allowed_q = allowed_q.filter(Dataset.is_public_demo == True)
    else:
        allowed_q = allowed_q.filter(or_(Dataset.is_public_demo == True, Dataset.owner_id == user.id))
    allowed_ids = {row[0] for row in allowed_q.all()} | {"system", None, ""}
    return [JobResponse(**j) for j in jobs if j.get("dataset_id") in allowed_ids]
