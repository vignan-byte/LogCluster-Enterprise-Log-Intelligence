import os
import pytest
from pathlib import Path
from fastapi.testclient import TestClient
from auth_helper import authenticate_client

from app.main import app
from app.ml.evaluation.supervised_benchmarks import (
    SyntheticBenchmarkDatasetGenerator,
    SupervisedAnomalyEvaluator,
    run_supervised_anomaly_benchmark
)
from app.ml.preprocessing.parser import (
    StandardLogParser,
    JSONLogParser,
    NginxApacheLogParser,
    CSVLogParser
)

client = TestClient(app)
FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_synthetic_benchmark_generator():
    """Verify synthetic benchmark generator produces realistic corpus with ground truth."""
    records, y_true, meta = SyntheticBenchmarkDatasetGenerator.generate_benchmark_corpus(
        n_samples=200,
        anomaly_ratio=0.08,
        seed=101
    )
    assert len(records) == 200
    assert len(y_true) == 200
    assert meta["total_samples"] == 200
    assert meta["anomaly_samples"] == 16
    assert sum(y_true == 1) == 16
    assert sum(y_true == 0) == 184


def test_supervised_evaluator_metrics():
    """Verify calculation of precision, recall, specificity, FPR, F1, and ROC-AUC."""
    import numpy as np
    y_true = np.array([0, 0, 0, 0, 1, 1, 1, 1, 0, 0])
    # Model predictions: correctly detects 3 anomalies, 1 false alarm, 1 missed
    y_pred = np.array([0, 0, 0, 1, 1, 1, 1, 0, 0, 0])
    y_scores = np.array([0.1, 0.2, 0.15, 0.85, 0.9, 0.95, 0.88, 0.3, 0.1, 0.05])

    metrics = SupervisedAnomalyEvaluator.evaluate(y_true, y_scores, y_pred)

    assert metrics["confusion_matrix"]["true_positives"] == 3
    assert metrics["confusion_matrix"]["false_positives"] == 1
    assert metrics["confusion_matrix"]["false_negatives"] == 1
    assert metrics["confusion_matrix"]["true_negatives"] == 5

    assert metrics["precision"] == round(3 / 4, 4)
    assert metrics["recall"] == round(3 / 4, 4)
    assert metrics["f1_score"] == round(0.75, 4)
    assert metrics["false_positive_rate"] == round(1 / 6, 4)
    assert metrics["roc_auc"] > 0.8


def test_isolation_forest_benchmark_run():
    """Verify leak-free Isolation Forest benchmark execution."""
    res = run_supervised_anomaly_benchmark(
        algorithm="isolation_forest",
        n_samples=300,
        anomaly_ratio=0.05,
        feature_type="tfidf",
        seed=42
    )
    assert res["status"] == "SUCCESS"
    assert res["algorithm"] == "ISOLATION_FOREST"
    metrics = res["evaluation_metrics"]
    assert metrics["total_samples"] == 300
    assert metrics["ground_truth_anomalies"] == 15
    # Isolation Forest should detect anomalies with high ROC-AUC on synthetic corpus
    assert metrics["roc_auc"] >= 0.70
    assert metrics["f1_score"] > 0.30
    assert "summary" in res


def test_lof_benchmark_run():
    """Verify leak-free Local Outlier Factor benchmark execution."""
    res = run_supervised_anomaly_benchmark(
        algorithm="lof",
        n_samples=250,
        anomaly_ratio=0.06,
        feature_type="tfidf",
        seed=42
    )
    assert res["status"] == "SUCCESS"
    assert res["algorithm"] == "LOF"
    metrics = res["evaluation_metrics"]
    assert metrics["total_samples"] == 250
    assert metrics["roc_auc"] >= 0.60


def test_benchmark_validation_api_endpoint():
    """Verify POST /api/v1/experiments/benchmark-validation endpoint returns full evaluation."""
    authenticate_client(client)
    response = client.post(
        "/api/v1/experiments/benchmark-validation?algorithm=isolation_forest&n_samples=200&anomaly_ratio=0.05"
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "SUCCESS"
    assert data["algorithm"] == "ISOLATION_FOREST"
    assert "evaluation_metrics" in data
    assert "precision" in data["evaluation_metrics"]
    assert "recall" in data["evaluation_metrics"]
    assert "f1_score" in data["evaluation_metrics"]
    assert "roc_auc" in data["evaluation_metrics"]


def test_multiformat_fixtures_parsing():
    """Verify all 6 multi-format fixtures parse without crashing."""
    # 1. Apache combined log
    apache_path = FIXTURES_DIR / "apache_combined.log"
    assert apache_path.exists()
    with open(apache_path, "r", encoding="utf-8") as f:
        apache_lines = f.readlines()
    parser_apache = NginxApacheLogParser()
    parsed_apache = [parser_apache.parse_line(l, idx + 1) for idx, l in enumerate(apache_lines)]
    assert len(parsed_apache) >= 5
    assert any("403" in (p.message or "") or "cat" in (p.message or "") for p in parsed_apache if p)

    # 2. Syslog
    syslog_path = FIXTURES_DIR / "syslog_systemd.log"
    assert syslog_path.exists()
    with open(syslog_path, "r", encoding="utf-8") as f:
        syslog_lines = f.readlines()
    parser_syslog = StandardLogParser()
    parsed_syslog = [parser_syslog.parse_line(l, idx + 1) for idx, l in enumerate(syslog_lines)]
    assert len(parsed_syslog) >= 5

    # 3. JSONL
    jsonl_path = FIXTURES_DIR / "audit_events.jsonl"
    assert jsonl_path.exists()
    with open(jsonl_path, "r", encoding="utf-8") as f:
        jsonl_lines = f.readlines()
    parser_json = JSONLogParser()
    parsed_jsonl = [parser_json.parse_line(l, idx + 1) for idx, l in enumerate(jsonl_lines)]
    assert len(parsed_jsonl) == 5

    # 4. CSV
    csv_path = FIXTURES_DIR / "metric_events.csv"
    assert csv_path.exists()
    with open(csv_path, "r", encoding="utf-8") as f:
        csv_lines = f.readlines()
    parser_csv = CSVLogParser()
    parsed_csv = []
    for idx, l in enumerate(csv_lines[1:]):
        rec = parser_csv.parse_line(l, idx + 1)
        if rec:
            parsed_csv.append(rec)
    assert len(parsed_csv) >= 4
