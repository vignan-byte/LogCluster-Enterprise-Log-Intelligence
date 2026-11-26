import pytest
from pydantic import ValidationError

from app.schemas.clustering import ClusteringRequest
from app.schemas.anomaly import AnomalyDetectionRequest
from app.schemas.visualization import VisualizationRequest
from app.services.ml_service import MLService
from app.ml.reduction.reducer import DimensionalityReducer
from app.ml.clustering.kmeans_clusterer import KMeansClusterer
from app.models.log_record import LogRecord

def test_clustering_schema_validation_boundaries():
    """Verify strict Pydantic boundary enforcement on ClusteringRequest."""
    # Invalid n_clusters < 2
    with pytest.raises(ValidationError):
        ClusteringRequest(n_clusters=1)

    # Invalid n_clusters > 50
    with pytest.raises(ValidationError):
        ClusteringRequest(n_clusters=51)

    # Invalid eps <= 0
    with pytest.raises(ValidationError):
        ClusteringRequest(eps=0.0)

    # Invalid min_samples < 1
    with pytest.raises(ValidationError):
        ClusteringRequest(min_samples=0)

    # Invalid batch_size < 64
    with pytest.raises(ValidationError):
        ClusteringRequest(batch_size=32)

def test_anomaly_schema_validation_boundaries():
    """Verify strict Pydantic boundary enforcement on AnomalyDetectionRequest."""
    # Invalid contamination <= 0
    with pytest.raises(ValidationError):
        AnomalyDetectionRequest(contamination=0.0)

    # Invalid contamination > 0.5
    with pytest.raises(ValidationError):
        AnomalyDetectionRequest(contamination=0.51)

    # Invalid n_neighbors < 2
    with pytest.raises(ValidationError):
        AnomalyDetectionRequest(n_neighbors=1)

def test_visualization_schema_validation_boundaries():
    """Verify strict Pydantic boundary enforcement on VisualizationRequest."""
    # Invalid perplexity < 5.0
    with pytest.raises(ValidationError):
        VisualizationRequest(perplexity=4.9)

    # Invalid sample_limit < 50
    with pytest.raises(ValidationError):
        VisualizationRequest(sample_limit=20)

def test_falsy_parameter_safety():
    """Verify that legitimate falsy parameters like random_state=0 are preserved and not overridden."""
    req = ClusteringRequest(random_state=0)
    assert req.random_state == 0
    assert req.random_state is not None

def test_umap_explicit_error_without_silent_tsne_spoofing():
    """Verify UMAP reduction raises an explicit ValueError when umap-learn is not installed."""
    records = [
        LogRecord(
            id=f"rec-{i}",
            dataset_id="test-ds",
            line_number=i,
            raw_text=f"Sample log line {i}",
            cleaned_text=f"sample log line {i}",
            message=f"Sample log line {i}",
            level="INFO"
        )
        for i in range(10)
    ]
    texts = [r.cleaned_text for r in records]
    from app.ml.features.vectorizer import LogFeatureExtractor
    X = LogFeatureExtractor(max_features=50).fit_transform(texts)

    # Since umap-learn is not installed in the environment, it MUST raise ValueError and NOT return t-SNE disguised as UMAP
    with pytest.raises(ValueError) as excinfo:
        DimensionalityReducer.reduce_umap(X, records)

    assert "umap-learn" in str(excinfo.value).lower()

def test_dataset_provenance_fingerprinting():
    """Verify SHA-256 dataset provenance fingerprinting is deterministic and tamper-sensitive."""
    rec_a1 = LogRecord(id="1", dataset_id="ds1", line_number=1, raw_text="msg 1", message="msg 1")
    rec_a2 = LogRecord(id="2", dataset_id="ds1", line_number=2, raw_text="msg 2", message="msg 2")

    fp1 = MLService.get_dataset_fingerprint([rec_a1, rec_a2])
    fp2 = MLService.get_dataset_fingerprint([rec_a1, rec_a2])
    assert len(fp1) == 64
    assert fp1 == fp2

    # Modified record produces different hash
    rec_tampered = LogRecord(id="2", dataset_id="ds1", line_number=2, raw_text="msg 2 tampered", message="msg 2 tampered")
    fp3 = MLService.get_dataset_fingerprint([rec_a1, rec_tampered])
    assert fp1 != fp3

def test_random_seed_reproducibility():
    """Verify that identical random_state generates identical cluster assignments."""
    records = [
        LogRecord(
            id=f"rec-{i}",
            dataset_id="ds-seed",
            line_number=i,
            raw_text=f"Authentication error {i % 3} from service {i % 2}",
            cleaned_text=f"authentication error {i % 3} from service {i % 2}",
            message=f"Authentication error {i % 3} from service {i % 2}",
            level="ERROR" if i % 2 == 0 else "INFO"
        )
        for i in range(60)
    ]
    texts = [r.cleaned_text for r in records]
    from app.ml.features.vectorizer import LogFeatureExtractor
    ext = LogFeatureExtractor(max_features=100)
    X = ext.fit_transform(texts)
    fn = ext.get_feature_names()

    k1 = KMeansClusterer(n_clusters=3, random_state=42)
    res1 = k1.fit_predict(X, records, fn)

    k2 = KMeansClusterer(n_clusters=3, random_state=42)
    res2 = k2.fit_predict(X, records, fn)

    assert res1["labels"] == res2["labels"]
    assert res1["silhouette_score"] == res2["silhouette_score"]
