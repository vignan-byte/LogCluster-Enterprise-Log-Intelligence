from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
from typing import List, Optional

from app.services.job_service import JobService, JobConflictError
from app.schemas.job import JobResponse

router = APIRouter()


@router.get("/{job_id}", response_model=JobResponse)
def get_job_status(job_id: str):
    job = JobService.get_job_status(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobResponse(**job)


@router.post("/{job_id}/cancel")
def cancel_job(job_id: str):
    success = JobService.cancel_job(job_id)
    if not success:
        job = JobService.get_job_status(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        return {"job_id": job_id, "status": job["status"], "message": "Job cannot be cancelled in its current state."}
    return {"job_id": job_id, "status": "CANCELLED", "message": "Job cancellation initiated successfully."}


@router.post("/{job_id}/retry")
def retry_job(job_id: str):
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
):
    jobs = JobService.list_jobs(dataset_id=dataset_id, limit=limit)
    return [JobResponse(**j) for j in jobs]
