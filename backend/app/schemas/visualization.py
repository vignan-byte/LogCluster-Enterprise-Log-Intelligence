from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class VisualizationPoint(BaseModel):
    id: str
    line_number: int
    x: float
    y: float
    cluster_id: Optional[int] = None
    is_anomaly: bool = False
    anomaly_score: Optional[float] = None
    level: str
    service: str
    message_preview: str
    timestamp: Optional[datetime] = None

class VisualizationRequest(BaseModel):
    method: str = Field("svd", description="svd, pca, tsne, umap")
    perplexity: float = Field(30.0, ge=5.0, le=100.0, description="t-SNE perplexity")
    sample_limit: int = Field(2000, ge=50, le=5000, description="Max points to reduce (bounded per method server-side)")
    random_state: int = Field(42, ge=0, le=2147483647, description="Seed for reproducibility")

class VisualizationResponse(BaseModel):
    dataset_id: str
    experiment_id: Optional[str] = None
    method: str
    total_points: int
    explained_variance_ratio: Optional[List[float]] = None  # Available for SVD/PCA
    total_variance_explained: Optional[float] = None
    execution_time_ms: float
    points: List[VisualizationPoint]
    method_note: str
