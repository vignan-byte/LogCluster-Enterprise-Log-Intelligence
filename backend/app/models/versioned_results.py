import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, Text, ForeignKey, Index
from app.db.session import Base

class ClusterAssignment(Base):
    __tablename__ = "cluster_assignments"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    experiment_id = Column(String(36), ForeignKey("ml_experiments.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    log_record_id = Column(String(36), ForeignKey("log_records.id", ondelete="CASCADE"), nullable=False, index=True)
    
    cluster_id = Column(Integer, nullable=True, index=True)  # -1 for noise, None for not evaluated
    assignment_status = Column(String(30), default="ASSIGNED", index=True)  # ASSIGNED, NOISE, NOT_EVALUATED, FAILED
    confidence = Column(Float, nullable=True)
    is_approximate = Column(Boolean, default=False)
    
    created_at = Column(DateTime, default=datetime.utcnow)

Index("idx_assignment_exp_record", ClusterAssignment.experiment_id, ClusterAssignment.log_record_id, unique=True)
Index("idx_assignment_exp_cluster", ClusterAssignment.experiment_id, ClusterAssignment.cluster_id)
Index("idx_assignment_exp_status", ClusterAssignment.experiment_id, ClusterAssignment.assignment_status)


class AnomalyResult(Base):
    __tablename__ = "anomaly_results"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    experiment_id = Column(String(36), ForeignKey("ml_experiments.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    log_record_id = Column(String(36), ForeignKey("log_records.id", ondelete="CASCADE"), nullable=False, index=True)
    
    anomaly_score = Column(Float, nullable=False, index=True)  # Normalized [0, 1]
    is_anomaly = Column(Boolean, default=False, index=True)
    evaluation_status = Column(String(30), default="EVALUATED", index=True)  # EVALUATED, NOT_EVALUATED
    outlier_type = Column(String(50), nullable=True)  # template_rarity, semantic_isolation, local_density, frequency_burst
    explanation = Column(Text, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)

Index("idx_anomaly_exp_record", AnomalyResult.experiment_id, AnomalyResult.log_record_id, unique=True)
Index("idx_anomaly_exp_is_anom", AnomalyResult.experiment_id, AnomalyResult.is_anomaly)


class ProjectionResult(Base):
    __tablename__ = "projection_results"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    experiment_id = Column(String(36), ForeignKey("ml_experiments.id", ondelete="CASCADE"), nullable=False, index=True)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    log_record_id = Column(String(36), ForeignKey("log_records.id", ondelete="CASCADE"), nullable=False, index=True)
    
    x = Column(Float, nullable=False)
    y = Column(Float, nullable=False)
    reduction_method = Column(String(50), nullable=False)  # svd, tsne, pca, umap
    
    created_at = Column(DateTime, default=datetime.utcnow)

Index("idx_projection_exp_record", ProjectionResult.experiment_id, ProjectionResult.log_record_id, unique=True)


class InvestigationNote(Base):
    __tablename__ = "investigation_notes"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    experiment_id = Column(String(36), ForeignKey("ml_experiments.id", ondelete="SET NULL"), nullable=True, index=True)
    log_record_id = Column(String(36), ForeignKey("log_records.id", ondelete="CASCADE"), nullable=True, index=True)
    cluster_id = Column(Integer, nullable=True)
    
    title = Column(String(255), nullable=False)
    notes = Column(Text, nullable=False)
    review_status = Column(String(50), default="INVESTIGATING", index=True)  # UNREVIEWED, INVESTIGATING, CONFIRMED_ANOMALY, BENIGN_FALSE_POSITIVE, RESOLVED
    author = Column(String(100), default="Analyst")
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class IncidentCandidate(Base):
    __tablename__ = "incident_candidates"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=True, index=True)
    experiment_id = Column(String(36), ForeignKey("ml_experiments.id", ondelete="SET NULL"), nullable=True, index=True)
    
    title = Column(String(255), nullable=False)
    severity = Column(String(20), default="HIGH", index=True)
    service = Column(String(100), nullable=False, index=True)
    event_count = Column(Integer, default=1)
    event_ids = Column(Text, nullable=True)  # JSON array of log_record IDs
    trigger_reason = Column(String(255), nullable=True)
    first_timestamp = Column(DateTime, nullable=True)
    last_timestamp = Column(DateTime, nullable=True)
    status = Column(String(50), default="DETECTED", index=True)  # DETECTED, INVESTIGATING, ACKNOWLEDGED, RECOVERING, RESOLVED, FALSE_POSITIVE
    
    # V5 Enterprise Additions
    root_cause_hypothesis = Column(Text, nullable=True)
    confidence_score = Column(Float, default=0.85)
    start_time = Column(DateTime, nullable=True)
    end_time = Column(DateTime, nullable=True)
    affected_services_json = Column(Text, nullable=True)
    evidence_json = Column(Text, nullable=True)
    troubleshooting_steps_json = Column(Text, nullable=True)
    recovery_verified = Column(Boolean, default=False)
    recovery_metrics_json = Column(Text, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
