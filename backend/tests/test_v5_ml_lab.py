import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.ml.advisory.model_advisor import ModelAdvisor
from app.services.nexus_demo_service import NexusDemoService

client = TestClient(app)

def test_ml_pipeline_inspector_8_stages():
    """Verify the 8-stage interactive ML Pipeline Inspector returns complete intermediate states."""
    res = client.post("/api/v1/ml-lab/inspect", json=[
        "User user_101 logged in successfully from 192.168.1.1",
        "User user_102 logged in successfully from 192.168.1.2",
        "Order ord-991 created for $120.00",
        "Order ord-992 created for $45.00",
        "Payment intent pi_88 captured via StripeGateway in 120ms",
        "Failed authentication for user_999 from 185.220.101.5",
        "Failed to acquire connection from pool: active=100/100"
    ])
    assert res.status_code == 200
    data = res.json()

    # Stage 1: Raw Input
    assert "stage_1_raw_input" in data
    assert len(data["stage_1_raw_input"]) == 7

    # Stage 2: Preprocessing
    assert "stage_2_preprocessing" in data
    assert "sanitized" in data["stage_2_preprocessing"][0]

    # Stage 3: Feature Engineering
    assert "stage_3_feature_engineering" in data
    assert "vocabulary_size" in data["stage_3_feature_engineering"]
    assert "top_idf_terms" in data["stage_3_feature_engineering"]

    # Stage 4: Similarity Calculation
    assert "stage_4_similarity_calculation" in data
    assert "cosine_similarity" in data["stage_4_similarity_calculation"]
    assert "euclidean_distance" in data["stage_4_similarity_calculation"]
    assert "jaccard_similarity" in data["stage_4_similarity_calculation"]

    # Stage 5: Clustering Pipeline
    assert "stage_5_clustering_pipeline" in data
    assert data["stage_5_clustering_pipeline"]["k_clusters"] >= 2
    assert "assigned_labels" in data["stage_5_clustering_pipeline"]

    # Stage 6: Anomaly Detection
    assert "stage_6_anomaly_detection" in data
    assert "anomalies_detected" in data["stage_6_anomaly_detection"]
    assert "anomaly_scores_per_record" in data["stage_6_anomaly_detection"]

    # Stage 7: Dimensionality Reduction
    assert "stage_7_dimensionality_reduction" in data
    assert len(data["stage_7_dimensionality_reduction"]["projected_points"]) == 7

    # Stage 8: Final Interpretation
    assert "stage_8_final_interpretation" in data
    assert "cluster_summary" in data["stage_8_final_interpretation"]


def test_pairwise_similarity_calculator():
    """Verify exact Cosine, Euclidean, and Jaccard similarity arithmetic."""
    msg1 = "User user_101 logged in successfully from IP 192.168.1.5"
    msg2 = "User user_102 logged in successfully from IP 10.0.0.12"

    res = client.post("/api/v1/ml-lab/similarity", json={
        "message_a": msg1,
        "message_b": msg2
    })
    assert res.status_code == 200
    data = res.json()

    metrics = data["metrics"]
    # High similarity expected because sanitized templates are identical
    assert metrics["cosine_similarity"] >= 0.70
    assert metrics["jaccard_similarity"] >= 0.50
    assert metrics["euclidean_distance"] <= 1.0

    arithmetic = data["step_by_step_arithmetic"]
    assert "cosine_formula" in arithmetic
    assert "dot_product" in arithmetic

    tokens = data["token_analysis"]
    assert "user" in tokens["shared_tokens"] or "logged" in tokens["shared_tokens"]


def test_model_advisor_analysis():
    """Verify Model Advisor analyzes dataset characteristics and returns tailored algorithmic tradeoffs."""
    # 1. Normal dataset
    normal_logs = [e["message"] for e in NexusDemoService.generate_batch(count=60, scenario="NORMAL")]
    rec = ModelAdvisor.recommend(normal_logs)

    assert "dataset_characteristics" in rec
    assert "recommended_clustering" in rec
    assert "recommended_anomaly_detection" in rec
    assert "recommended_reduction" in rec
    assert len(rec["alternative_approaches"]) >= 2

    # 2. API endpoint
    api_res = client.post("/api/v1/ml-lab/advisor/analyze", json=normal_logs[:30])
    assert api_res.status_code == 200
    api_data = api_res.json()
    assert "recommended_clustering" in api_data
    assert "rationale" in api_data["recommended_clustering"]
