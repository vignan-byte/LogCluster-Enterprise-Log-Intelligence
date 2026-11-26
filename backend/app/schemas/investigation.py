from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

class TemplateFrequencyItem(BaseModel):
    template: str
    count: int
    percentage: float
    sample_message: str
    is_rare: bool
    services: List[str]
    severity_breakdown: Dict[str, int]

class PatternAnalysisResponse(BaseModel):
    dataset_id: str
    total_templates: int
    frequent_templates: List[TemplateFrequencyItem]
    rare_templates: List[TemplateFrequencyItem]
    singleton_count: int

class IncidentCandidateCreate(BaseModel):
    title: str
    severity: str = "HIGH"
    service: str
    event_ids: List[str]
    trigger_reason: str
    experiment_id: Optional[str] = None

class IncidentCandidateResponse(BaseModel):
    id: str
    dataset_id: str
    experiment_id: Optional[str] = None
    title: str
    severity: str
    service: str
    event_count: int
    event_ids: List[str]
    trigger_reason: str
    first_timestamp: Optional[datetime] = None
    last_timestamp: Optional[datetime] = None
    status: str
    created_at: datetime

class InvestigationNoteCreate(BaseModel):
    title: str
    notes: str
    review_status: Optional[str] = "INVESTIGATING"  # UNREVIEWED, INVESTIGATING, CONFIRMED_ANOMALY, BENIGN_FALSE_POSITIVE, RESOLVED
    author: Optional[str] = "Analyst"
    log_record_id: Optional[str] = None
    cluster_id: Optional[int] = None
    experiment_id: Optional[str] = None

class InvestigationNoteUpdate(BaseModel):
    title: Optional[str] = None
    notes: Optional[str] = None
    review_status: Optional[str] = None
    author: Optional[str] = None

class InvestigationNoteResponse(BaseModel):
    id: str
    dataset_id: str
    experiment_id: Optional[str] = None
    log_record_id: Optional[str] = None
    cluster_id: Optional[int] = None
    title: str
    notes: str
    review_status: str
    author: str
    created_at: datetime
    updated_at: datetime
