from fastapi import APIRouter, HTTPException, Query
from typing import List, Optional

from app.services.job_service import JobService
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

@router.get("", response_model=List[JobResponse])
def list_jobs(
    dataset_id: Optional[str] = Query(None, description="Filter jobs by dataset ID"),
    limit: int = Query(50, ge=1, le=200)
):
    jobs = JobService.list_jobs(dataset_id=dataset_id, limit=limit)
    return [JobResponse(**j) for j in jobs]
