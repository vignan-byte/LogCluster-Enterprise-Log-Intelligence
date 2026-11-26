import pytest
import numpy as np
import scipy.sparse as sp
from dataclasses import dataclass

from app.ml.features.vectorizer import LogFeatureExtractor
from app.ml.reduction.reducer import DimensionalityReducer

@dataclass
class DummyRecord:
    id: str
    line_number: int
    message: str
    level: str = "INFO"
    service: str = "app"
    cluster_id: int = 1
    is_anomaly: bool = False
    anomaly_score: float = 0.05
    timestamp: str = "2026-11-22T10:00:00"

def test_truncated_svd_reduction():
    records = [
        DummyRecord(str(i), i, f"message log line event {i}") for i in range(1, 20)
    ]
    texts = [r.message for r in records]
    X = LogFeatureExtractor(max_features=50).fit_transform(texts)
    
    res = DimensionalityReducer.reduce_svd(X, records, random_state=42)
    assert res["method"] == "svd"
    assert len(res["points"]) == 19
    assert len(res["explained_variance_ratio"]) == 2
    assert res["total_variance_explained"] > 0.0
    
    # Each point has x, y coordinates
    p = res["points"][0]
    assert "x" in p and "y" in p
    assert p["id"] == "1"

def test_tsne_reduction():
    records = [
        DummyRecord(str(i), i, f"service event item {i % 4} processed") for i in range(1, 30)
    ]
    texts = [r.message for r in records]
    X = LogFeatureExtractor(max_features=50).fit_transform(texts)
    
    res = DimensionalityReducer.reduce_tsne(X, records, perplexity=10.0, random_state=42)
    assert res["method"] == "tsne"
    assert len(res["points"]) == 29
