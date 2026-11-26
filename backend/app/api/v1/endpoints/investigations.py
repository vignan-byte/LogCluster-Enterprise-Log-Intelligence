from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List

from app.db.session import get_db
from app.services.investigation_service import InvestigationService
from app.schemas.investigation import (
    InvestigationNoteCreate,
    InvestigationNoteResponse,
    IncidentCandidateResponse
)

router = APIRouter()

@router.get("/patterns/{dataset_id}")
def get_template_patterns(
    dataset_id: str,
    limit: int = Query(50, ge=5, le=200),
    db: Session = Depends(get_db)
):
    try:
        return InvestigationService.get_template_patterns(db, dataset_id, limit=limit)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Pattern analysis failed: {str(e)}")

@router.get("/incidents/{dataset_id}", response_model=List[IncidentCandidateResponse])
def get_incident_candidates(
    dataset_id: str,
    db: Session = Depends(get_db)
):
    try:
        candidates = InvestigationService.detect_incident_candidates(db, dataset_id)
        results = []
        import json
        for c in candidates:
            try:
                eids = json.loads(c.event_ids) if isinstance(c.event_ids, str) else []
            except:
                eids = []
            results.append(IncidentCandidateResponse(
                id=c.id,
                dataset_id=c.dataset_id,
                experiment_id=c.experiment_id,
                title=c.title,
                severity=c.severity,
                service=c.service,
                event_count=c.event_count,
                event_ids=eids,
                trigger_reason=c.trigger_reason,
                first_timestamp=c.first_timestamp,
                last_timestamp=c.last_timestamp,
                status=c.status,
                created_at=c.created_at
            ))
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch incident candidates: {str(e)}")

@router.get("/notes/{dataset_id}", response_model=List[InvestigationNoteResponse])
def list_investigation_notes(
    dataset_id: str,
    db: Session = Depends(get_db)
):
    notes = InvestigationService.list_notes(db, dataset_id)
    return [InvestigationNoteResponse(
        id=n.id,
        dataset_id=n.dataset_id,
        experiment_id=n.experiment_id,
        log_record_id=n.log_record_id,
        cluster_id=n.cluster_id,
        title=n.title,
        notes=n.notes,
        review_status=n.review_status,
        author=n.author,
        created_at=n.created_at,
        updated_at=n.updated_at
    ) for n in notes]

@router.post("/notes/{dataset_id}", response_model=InvestigationNoteResponse)
def create_investigation_note(
    dataset_id: str,
    req: InvestigationNoteCreate,
    db: Session = Depends(get_db)
):
    try:
        n = InvestigationService.create_note(
            db=db,
            dataset_id=dataset_id,
            title=req.title,
            notes=req.notes,
            review_status=req.review_status or "INVESTIGATING",
            author=req.author or "Analyst",
            log_record_id=req.log_record_id,
            cluster_id=req.cluster_id,
            experiment_id=req.experiment_id
        )
        return InvestigationNoteResponse(
            id=n.id,
            dataset_id=n.dataset_id,
            experiment_id=n.experiment_id,
            log_record_id=n.log_record_id,
            cluster_id=n.cluster_id,
            title=n.title,
            notes=n.notes,
            review_status=n.review_status,
            author=n.author,
            created_at=n.created_at,
            updated_at=n.updated_at
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create note: {str(e)}")

@router.patch("/notes/{note_id}/status", response_model=InvestigationNoteResponse)
def update_note_status(
    note_id: str,
    status: str = Query(..., description="UNREVIEWED, INVESTIGATING, CONFIRMED_ANOMALY, BENIGN_FALSE_POSITIVE, RESOLVED"),
    db: Session = Depends(get_db)
):
    note = InvestigationService.update_note_status(db, note_id, status)
    if not note:
        raise HTTPException(status_code=404, detail="Investigation note not found")
    return InvestigationNoteResponse(
        id=note.id,
        dataset_id=note.dataset_id,
        experiment_id=note.experiment_id,
        log_record_id=note.log_record_id,
        cluster_id=note.cluster_id,
        title=note.title,
        notes=note.notes,
        review_status=note.review_status,
        author=note.author,
        created_at=note.created_at,
        updated_at=note.updated_at
    )

@router.delete("/notes/{note_id}")
def delete_note(note_id: str, db: Session = Depends(get_db)):
    success = InvestigationService.delete_note(db, note_id)
    if not success:
        raise HTTPException(status_code=404, detail="Investigation note not found")
    return {"status": "success", "message": "Note deleted successfully"}
