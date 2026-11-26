import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, Text, DateTime
from app.db.session import Base

class BehaviorBaseline(Base):
    __tablename__ = "behavior_baselines"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    dataset_id = Column(String(36), nullable=True, index=True)
    version = Column(Integer, default=1, nullable=False)
    status = Column(String(30), default="ESTABLISHED", nullable=False)  # ESTABLISHED, DRIFTED, INSUFFICIENT_EVIDENCE, CALIBRATING
    window_seconds = Column(Integer, default=300)
    sample_count = Column(Integer, default=0)
    normal_error_rate = Column(Float, default=0.01)
    normal_anomaly_score_mean = Column(Float, default=0.15)
    normal_anomaly_score_std = Column(Float, default=0.05)
    service_distribution_json = Column(Text, nullable=True)
    top_templates_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
