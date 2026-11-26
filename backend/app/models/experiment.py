import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, Text, ForeignKey, Index
from app.db.session import Base

class MLExperiment(Base):
    __tablename__ = "ml_experiments"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    
    task_type = Column(String(50), nullable=False, index=True)  # CLUSTERING, ANOMALY, REDUCTION
    algorithm = Column(String(50), nullable=False, index=True)  # KMEANS, MINIBATCH_KMEANS, KMEDOIDS, DBSCAN, HIERARCHICAL, ISOLATION_FOREST, LOF, SVD, PCA, TSNE, UMAP
    parameters = Column(Text, nullable=False)  # JSON string of hyperparameters
    
    # Quantitative evaluation metrics
    metrics = Column(Text, nullable=True)  # JSON string: silhouette, davies_bouldin, calinski_harabasz, etc.
    execution_time_ms = Column(Float, default=0.0)
    memory_mb = Column(Float, nullable=True)
    sample_size = Column(Integer, default=0)
    evaluated_samples = Column(Integer, default=0)
    is_approximate = Column(Boolean, default=False)
    sampling_ratio = Column(Float, default=1.0)
    
    feature_type = Column(String(50), default="word_tfidf")
    dataset_fingerprint = Column(String(64), nullable=True)
    is_active = Column(Boolean, default=True, index=True)
    
    status = Column(String(50), default="COMPLETED", index=True)  # COMPLETED, FAILED, RUNNING
    error_message = Column(Text, nullable=True)
    summary_text = Column(Text, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

Index("idx_exp_dataset_active", MLExperiment.dataset_id, MLExperiment.task_type, MLExperiment.is_active)
