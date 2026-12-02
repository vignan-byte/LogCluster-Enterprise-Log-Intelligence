from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

class AnomalyDetectionRequest(BaseModel):
    algorithm: str = Field("isolation_forest", description="isolation_forest, lof")
    contamination: float = Field(0.05, gt=0.0, le=0.5, description="Expected fraction of anomalies")
    n_neighbors: int = Field(20, ge=2, le=100, description="For LOF")
    feature_type: str = Field("word_tfidf", description="word_tfidf, char_tfidf, template_tfidf")
    max_features: int = Field(1000, ge=50, le=2000, description="TF-IDF vocabulary limit")
    random_state: int = Field(42, ge=0, le=2147483647, description="Seed for reproducibility")

class AnomalyEventResponse(BaseModel):
    id: str
    line_number: int
    timestamp: Optional[datetime] = None
    level: str
    service: str
    source: str
    message: str
    template: str
    anomaly_score: float  # [0, 1]
    outlier_type: str  # template_rarity, content_novelty, frequency_spike, semantic_isolation
    cluster_id: Optional[int] = None
    explanation: str

class AnomalyDetectionResponse(BaseModel):
    dataset_id: str
    experiment_id: Optional[str] = None
    algorithm: str
    total_events: int
    anomalies_detected: int
    anomaly_percentage: float
    score_threshold: float
    execution_time_ms: float
    top_anomalies: List[AnomalyEventResponse]
    severity_breakdown: Dict[str, int]
    service_breakdown: Dict[str, int]
