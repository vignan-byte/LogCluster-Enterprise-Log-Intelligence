import pytest
import numpy as np
import scipy.sparse as sp
from dataclasses import dataclass

from app.ml.features.vectorizer import LogFeatureExtractor
from app.ml.preprocessing.cleaner import LogCleaner
from app.ml.anomaly.isolation_forest import IsolationForestDetector
from app.ml.anomaly.local_outlier_factor import LOFDetector
from app.ml.anomaly.context_analyzer import LogContextAnalyzer

@dataclass
class DummyRecord:
    id: str
    line_number: int
    message: str
    template: str
    cleaned_text: str = ""
    level: str = "INFO"
    service: str = "auth"
    source: str = "sys"
    timestamp: str = "2026-11-22T10:00:00"
    cluster_id: int = 1

def test_isolation_forest_anomaly_detection():
    # 24 normal auth logs and 1 very unusual payload injection
    records = []
    for i in range(1, 25):
        msg = f"user {i} logged in successfully"
        records.append(
            DummyRecord(str(i), i, msg, "user <*> logged in successfully", cleaned_text=LogCleaner.clean_text(msg))
        )
    exploit_msg = "CRITICAL buffer overflow exploit attempt /bin/sh shellcode detected"
    records.append(
        DummyRecord("25", 25, exploit_msg, "CRITICAL buffer overflow exploit", cleaned_text=LogCleaner.clean_text(exploit_msg), level="CRITICAL")
    )
    
    texts = [r.cleaned_text for r in records]
    extractor = LogFeatureExtractor(max_features=50)
    X = extractor.fit_transform(texts)
    
    detector = IsolationForestDetector(contamination=0.08, random_state=42)
    res = detector.fit_predict(X, records)
    
    assert res["anomalies_detected"] >= 1
    assert len(res["top_anomalies"]) >= 1
    # Check score normalization [0, 1]
    scores = res["anomaly_scores"]
    assert all(0.0 <= s <= 1.0 for s in scores)
    
    # The exploit line should be ranked as top anomaly
    top_anom = res["top_anomalies"][0]
    assert top_anom["line_number"] == 25

def test_lof_anomaly_detection():
    records = [
        DummyRecord(str(i), i, f"query items from db cache slot {i % 3}", "query items from db cache")
        for i in range(1, 30)
    ]
    records.append(
        DummyRecord("31", 31, "UNKNOWN protocol violation packet format invalid corrupted payload", "protocol violation", level="ERROR")
    )
    
    texts = [r.message for r in records]
    extractor = LogFeatureExtractor(max_features=50)
    X = extractor.fit_transform(texts)
    
    detector = LOFDetector(n_neighbors=5, contamination=0.08)
    res = detector.fit_predict(X, records)
    
    assert res["anomalies_detected"] >= 1
    scores = res["anomaly_scores"]
    assert all(0.0 <= s <= 1.0 for s in scores)

def test_context_analyzer():
    records = [
        DummyRecord("1", 1, "repeated common event", "template_common"),
        DummyRecord("2", 2, "repeated common event", "template_common"),
        DummyRecord("3", 3, "repeated common event", "template_common"),
        DummyRecord("4", 4, "one off rare event", "template_rare", level="INFO")
    ]
    scores = [0.1, 0.1, 0.1, 0.9]
    is_anom = [False, False, False, True]
    
    enriched = LogContextAnalyzer.enrich_anomalies(records, scores, is_anom)
    assert len(enriched) == 4
    assert enriched[3]["outlier_type"] == "template_rarity"
    assert enriched[3]["template_frequency"] == 1
