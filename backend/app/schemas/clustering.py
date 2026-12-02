from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any

class ClusteringRequest(BaseModel):
    algorithm: str = Field("kmeans", description="kmeans, minibatch_kmeans, kmedoids, dbscan, hierarchical")
    n_clusters: int = Field(5, ge=2, le=50, description="For kmeans/minibatch_kmeans/kmedoids/hierarchical")
    eps: float = Field(0.35, gt=0.0, le=2.0, description="DBSCAN cosine distance threshold")
    min_samples: int = Field(3, ge=1, le=100, description="DBSCAN min points")
    approximate: bool = Field(False, description="Enable fast approximate KNN neighbor assignment for DBSCAN")
    linkage: str = Field("average", description="For hierarchical: average, complete, single, ward")
    feature_type: str = Field("word_tfidf", description="word_tfidf, char_tfidf, template_tfidf")
    batch_size: int = Field(1024, ge=64, le=10000, description="For MiniBatchKMeans")
    sample_limit: int = Field(10000, ge=100, le=20000, description="Max sample evaluation limit (bounded per algorithm server-side)")
    max_features: int = Field(1000, ge=50, le=2000, description="TF-IDF vocabulary limit")
    random_state: int = Field(42, ge=0, le=2147483647, description="Seed for reproducibility")

class ClusterSummary(BaseModel):
    cluster_id: int
    name: str
    size: int
    percentage: float
    representative_template: str
    top_terms: List[str]
    sample_log_id: Optional[str] = None
    sample_message: Optional[str] = None
    dominant_level: str
    dominant_service: str
    is_true_medoid: Optional[bool] = False

class ClusteringResponse(BaseModel):
    dataset_id: str
    experiment_id: Optional[str] = None
    algorithm: str
    n_clusters: int
    evaluated_samples: Optional[int] = None
    total_samples: Optional[int] = None
    sampling_ratio: Optional[float] = 1.0
    is_approximate: Optional[bool] = False
    noise_count: int
    noise_percentage: float
    silhouette_score: Optional[float] = None
    davies_bouldin_index: Optional[float] = None
    calinski_harabasz_index: Optional[float] = None
    stability_score: Optional[float] = None
    execution_time_ms: float
    cluster_summaries: List[ClusterSummary]
    metrics_notes: Optional[str] = None
    dendrogram: Optional[Dict[str, Any]] = None

class ElbowPoint(BaseModel):
    k: int
    inertia: float
    silhouette: Optional[float] = None

class ElbowCurveResponse(BaseModel):
    dataset_id: str
    points: List[ElbowPoint]
    optimal_k: Optional[int] = None
    execution_time_ms: float

class KDistanceCurveResponse(BaseModel):
    dataset_id: str
    k: int
    distances: List[float]
    suggested_eps: float
    execution_time_ms: float
