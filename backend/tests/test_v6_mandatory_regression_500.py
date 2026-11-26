import os
import json
import pytest
from app.ml.preprocessing.parser import AutoDetectParser, StandardLogParser
from app.ml.features.vectorizer import LogFeatureExtractor
from app.ml.clustering.kmeans_clusterer import KMeansClusterer
from app.ml.anomaly.isolation_forest import IsolationForestDetector

@pytest.fixture
def fixture_paths():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    project_dir = os.path.abspath(os.path.join(base_dir, "..", ".."))
    samples_dir = os.path.join(project_dir, "data", "samples")
    return {
        "log": os.path.join(samples_dir, "regression_500.log"),
        "jsonl": os.path.join(samples_dir, "regression_500.jsonl"),
        "manifest": os.path.join(samples_dir, "regression_500_manifest.json")
    }

def test_mandatory_regression_500_manifest_and_files(fixture_paths):
    assert os.path.exists(fixture_paths["log"]), "regression_500.log must exist"
    assert os.path.exists(fixture_paths["jsonl"]), "regression_500.jsonl must exist"
    assert os.path.exists(fixture_paths["manifest"]), "regression_500_manifest.json must exist"

    with open(fixture_paths["manifest"], "r", encoding="utf-8") as f:
        manifest = json.load(f)

    assert manifest["total_records"] == 500
    assert manifest["severity_distribution"]["INFO"] == 400
    assert manifest["severity_distribution"]["WARN"] == 40
    assert manifest["severity_distribution"]["ERROR"] == 60

def test_mandatory_regression_500_parser_and_bom(fixture_paths):
    # Verify raw byte starts with UTF-8 BOM \xef\xbb\xbf
    with open(fixture_paths["log"], "rb") as f:
        raw_header = f.read(3)
        assert raw_header == b"\xef\xbb\xbf", "regression_500.log must start with UTF-8 BOM"

    # Read with utf-8-sig
    with open(fixture_paths["log"], "r", encoding="utf-8-sig") as f:
        lines = [line.strip() for line in f if line.strip()]

    assert len(lines) == 500, f"Expected exactly 500 lines, found {len(lines)}"

    # Parse all lines
    parser, format_name = AutoDetectParser.get_parser(lines[:20])
    assert format_name == "standard"
    parsed_records = []
    level_counts = {"INFO": 0, "WARN": 0, "ERROR": 0}
    extracted_services = set()

    for idx, line in enumerate(lines):
        rec = parser.parse_line(line, line_number=idx + 1)
        assert rec is not None, f"Failed to parse line {idx + 1}: {line}"
        parsed_records.append(rec)
        lvl = rec.level.upper()
        if lvl in level_counts:
            level_counts[lvl] += 1
        extracted_services.add(rec.service)

    # Line 1 verification
    first = parsed_records[0]
    assert first.timestamp is not None or first.timestamp_str is not None
    assert "\ufeff" not in (first.raw_text or "")
    assert "\ufeff" not in (first.message or "")
    assert first.service in ("auth-service", "order-service", "payment-service", "db-service", "api-gateway")

    # Strict distribution verification
    assert level_counts["INFO"] == 400
    assert level_counts["WARN"] == 40
    assert level_counts["ERROR"] == 60

    # Strict microservice verification
    expected_services = {"auth-service", "order-service", "payment-service", "db-service", "api-gateway"}
    assert expected_services.issubset(extracted_services), f"Missing services: {expected_services - extracted_services}"
    assert "app" not in extracted_services
    assert "INFO" not in extracted_services

def test_mandatory_regression_500_clustering_and_naming(fixture_paths):
    with open(fixture_paths["log"], "r", encoding="utf-8-sig") as f:
        lines = [line.strip() for line in f if line.strip()]

    parser, _ = AutoDetectParser.get_parser(lines[:20])
    records = [parser.parse_line(l, idx + 1) for idx, l in enumerate(lines)]

    # Feature extraction
    texts = [r.message for r in records]
    extractor = LogFeatureExtractor(max_features=100)
    X = extractor.fit_transform(texts)
    feature_names = extractor.get_feature_names()

    # Test KMeans with k=5
    clusterer_5 = KMeansClusterer(n_clusters=5, random_state=42)
    result_5 = clusterer_5.fit_predict(X, records, feature_names)

    assert result_5["n_clusters"] == 5
    assert len(result_5["cluster_summaries"]) == 5
    # Verify descriptive cluster naming (Bug 07 fix)
    for cs in result_5["cluster_summaries"]:
        c_name = cs["name"] if isinstance(cs, dict) else cs.name
        top_terms = cs["top_terms"] if isinstance(cs, dict) else cs.top_terms
        assert not c_name.startswith("Cluster "), f"Cluster name '{c_name}' should be descriptive!"
        assert len(top_terms) > 0

    # Test KMeans with k=9
    clusterer_9 = KMeansClusterer(n_clusters=9, random_state=42)
    result_9 = clusterer_9.fit_predict(X, records, feature_names)
    assert result_9["n_clusters"] == 9
    assert len(result_9["cluster_summaries"]) == 9

def test_mandatory_regression_500_anomaly_and_reproducibility(fixture_paths):
    with open(fixture_paths["log"], "r", encoding="utf-8-sig") as f:
        lines = [line.strip() for line in f if line.strip()]

    parser, _ = AutoDetectParser.get_parser(lines[:20])
    records = [parser.parse_line(l, idx + 1) for idx, l in enumerate(lines)]

    texts = [r.message for r in records]
    extractor = LogFeatureExtractor(max_features=100)
    X = extractor.fit_transform(texts)

    # Run 1: Isolation Forest contamination=0.12 (60 anomalies expected)
    detector_a = IsolationForestDetector(contamination=0.12, random_state=42)
    res_a = detector_a.fit_predict(X, records)

    # Run 2: Exact same configuration
    detector_b = IsolationForestDetector(contamination=0.12, random_state=42)
    res_b = detector_b.fit_predict(X, records)

    # Deterministic reproducibility check
    assert res_a["anomalies_detected"] == res_b["anomalies_detected"]
    assert res_a["is_anomaly"] == res_b["is_anomaly"]
    assert res_a["anomaly_scores"] == res_b["anomaly_scores"]

    # Verify anomalies capture the failure injection window (records 441 to 500)
    anom_indices = [idx + 1 for idx, is_anom in enumerate(res_a["is_anomaly"]) if is_anom]
    failure_window_lines = set(range(441, 501))
    overlap = set(anom_indices).intersection(failure_window_lines)
    assert len(overlap) >= 30, f"Expected high recall on failure window, got {len(overlap)}/60"

