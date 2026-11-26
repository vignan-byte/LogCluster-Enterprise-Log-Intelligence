import pytest
import numpy as np
import scipy.sparse as sp
from dataclasses import dataclass
from typing import Optional

from app.ml.features.vectorizer import LogFeatureExtractor
from app.ml.clustering.kmeans_clusterer import KMeansClusterer
from app.ml.clustering.dbscan_clusterer import DBSCANClusterer
from app.ml.clustering.hierarchical_clusterer import HierarchicalClusterer
from app.ml.evaluation.metrics import ClusteringMetricsEvaluator

@dataclass
class DummyRecord:
    id: str
    line_number: int
    message: str
    template: str
    level: str = "INFO"
    service: str = "app"

def test_tfidf_feature_extraction():
    texts = [
        "user authenticated successfully via password",
        "oauth token refresh operation completed",
        "database connection pool exhausted timeout",
        "database query executed in 12ms",
        "user logout clean session terminated"
    ]
    extractor = LogFeatureExtractor(max_features=100)
    X = extractor.fit_transform(texts)
    
    assert sp.issparse(X)
    assert X.shape[0] == 5
    # Check L2 normalization (sum of squares per row should be ~1.0)
    row_norms = np.asarray(sp.linalg.norm(X, axis=1)).flatten()
    np.testing.assert_allclose(row_norms, 1.0, rtol=1e-5)

def test_kmeans_clustering():
    records = [
        DummyRecord("1", 1, "user login success", "user login success"),
        DummyRecord("2", 2, "user login ok", "user login ok"),
        DummyRecord("3", 3, "db error connection failed", "db error connection failed"),
        DummyRecord("4", 4, "db timeout pool dead", "db timeout pool dead"),
        DummyRecord("5", 5, "cache miss for key", "cache miss for key"),
        DummyRecord("6", 6, "cache evicted key", "cache evicted key")
    ]
    texts = [r.message for r in records]
    extractor = LogFeatureExtractor(max_features=50)
    X = extractor.fit_transform(texts)
    
    kmeans = KMeansClusterer(n_clusters=3, random_state=42)
    res = kmeans.fit_predict(X, records, extractor.get_feature_names())
    
    assert res["n_clusters"] == 3
    assert len(res["labels"]) == 6
    assert res["silhouette_score"] is not None
    assert len(res["cluster_summaries"]) == 3

def test_dbscan_clustering_cosine():
    records = [
        DummyRecord("1", 1, "auth success user 1", "auth success"),
        DummyRecord("2", 2, "auth success user 2", "auth success"),
        DummyRecord("3", 3, "auth success user 3", "auth success"),
        DummyRecord("4", 4, "unique alien event message xyz123", "unique event") # Outlier
    ]
    texts = [r.message for r in records]
    extractor = LogFeatureExtractor(max_features=50)
    X = extractor.fit_transform(texts)
    
    dbscan = DBSCANClusterer(eps=0.4, min_samples=2)
    res = dbscan.fit_predict(X, records, extractor.get_feature_names())
    
    assert res["noise_count"] >= 1
    assert -1 in res["labels"]

def test_hierarchical_clustering():
    records = [
        DummyRecord("1", 1, "disk read error", "disk read error"),
        DummyRecord("2", 2, "disk write failure", "disk write failure"),
        DummyRecord("3", 3, "network packet dropped", "network packet dropped"),
        DummyRecord("4", 4, "network interface reset", "network interface reset")
    ]
    texts = [r.message for r in records]
    extractor = LogFeatureExtractor(max_features=50)
    X = extractor.fit_transform(texts)
    
    hc = HierarchicalClusterer(n_clusters=2, linkage="average")
    res = hc.fit_predict(X, records, extractor.get_feature_names())
    
    assert res["n_clusters"] == 2
    assert len(res["labels"]) == 4

def test_metrics_edge_case_single_cluster():
    X = sp.csr_matrix(np.random.rand(10, 5))
    labels = np.zeros(10, dtype=int) # All in cluster 0
    res = ClusteringMetricsEvaluator.evaluate(X, labels)
    
    # When n_clusters < 2, Silhouette & DB must be None, NOT fake 0.0
    assert res["silhouette_score"] is None
    assert res["davies_bouldin_index"] is None
    assert any("undefined" in note for note in res["notes"])
