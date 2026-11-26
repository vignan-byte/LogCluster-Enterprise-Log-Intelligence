import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, Text, ForeignKey, Index
from app.db.session import Base

class LogRecord(Base):
    __tablename__ = "log_records"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    line_number = Column(Integer, nullable=False)
    
    raw_text = Column(Text, nullable=False)
    cleaned_text = Column(Text, nullable=False)
    template = Column(Text, nullable=True)
    
    timestamp = Column(DateTime, nullable=True, index=True)
    timestamp_str = Column(String(100), nullable=True)
    level = Column(String(20), default="INFO", index=True)  # INFO, WARN, ERROR, DEBUG, CRITICAL, UNKNOWN
    source = Column(String(100), default="default", index=True)
    service = Column(String(100), default="unknown", index=True)
    message = Column(Text, nullable=False)
    
    is_duplicate = Column(Boolean, default=False)
    
    # ML Clustering annotations
    cluster_id = Column(Integer, nullable=True, index=True)  # -1 for noise in DBSCAN
    cluster_algorithm = Column(String(50), nullable=True)
    
    # ML Anomaly annotations
    anomaly_score = Column(Float, nullable=True)  # [0, 1] normalized suspiciousness score
    is_anomaly = Column(Boolean, default=False, index=True)
    anomaly_algorithm = Column(String(50), nullable=True)
    outlier_type = Column(String(50), nullable=True)  # template_rarity, semantic_outlier, etc.
    
    # 2D coordinates for interactive visualization
    coord_x = Column(Float, nullable=True)
    coord_y = Column(Float, nullable=True)
    reduction_method = Column(String(50), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

Index("idx_dataset_level", LogRecord.dataset_id, LogRecord.level)
Index("idx_dataset_cluster", LogRecord.dataset_id, LogRecord.cluster_id)
Index("idx_dataset_anomaly", LogRecord.dataset_id, LogRecord.is_anomaly)
