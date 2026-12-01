import pytest
from fastapi.testclient import TestClient
from app.main import app
from auth_helper import authenticate_client

client = TestClient(app)
authenticate_client(client)

def test_health_check_endpoint():
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["database"] == "healthy"
    assert "clustering" in data["supported_algorithms"]

def test_settings_endpoint():
    res = client.get("/api/v1/settings")
    assert res.status_code == 200
    data = res.json()
    assert "max_upload_size_mb" in data
    assert "ml_defaults" in data

def test_datasets_and_pipeline_workflow():
    # 1. Seed or list datasets
    res = client.post("/api/v1/datasets/seed-samples")
    assert res.status_code in [200, 201]
    datasets = res.json()
    assert len(datasets) > 0
    
    dataset_id = datasets[0]["id"]
    
    # 2. Dataset stats
    stats_res = client.get(f"/api/v1/datasets/{dataset_id}/stats")
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert stats["total_logs"] > 0
    assert "level_counts" in stats

    # 3. Query logs with pagination
    logs_res = client.get(f"/api/v1/logs/{dataset_id}?page=1&page_size=10")
    assert logs_res.status_code == 200
    logs = logs_res.json()
    assert logs["total"] > 0
    assert len(logs["items"]) <= 10

    # 4. Search filter in logs
    search_res = client.get(f"/api/v1/logs/{dataset_id}?query=user&page=1&page_size=5")
    assert search_res.status_code == 200

    # 5. Run clustering
    cluster_payload = {
        "algorithm": "kmeans",
        "n_clusters": 4,
        "random_state": 42
    }
    cluster_res = client.post(f"/api/v1/clustering/{dataset_id}/run", json=cluster_payload)
    assert cluster_res.status_code == 200
    c_data = cluster_res.json()
    assert c_data["n_clusters"] == 4
    assert len(c_data["cluster_summaries"]) == 4

    # 6. Run anomaly detection
    anomaly_payload = {
        "algorithm": "isolation_forest",
        "contamination": 0.05,
        "random_state": 42
    }
    anom_res = client.post(f"/api/v1/anomalies/{dataset_id}/run", json=anomaly_payload)
    assert anom_res.status_code == 200
    a_data = anom_res.json()
    assert a_data["anomalies_detected"] > 0

    # 7. Run 2D visualization
    viz_payload = {
        "method": "svd",
        "random_state": 42
    }
    viz_res = client.post(f"/api/v1/visualizations/{dataset_id}/run", json=viz_payload)
    assert viz_res.status_code == 200
    v_data = viz_res.json()
    assert len(v_data["points"]) > 0

    # 8. Experiment comparison matrix
    exp_res = client.get(f"/api/v1/experiments/{dataset_id}/matrix")
    assert exp_res.status_code == 200
    matrix = exp_res.json()
    assert len(matrix["experiments"]) >= 2

    # 9. Reports: JSON, CSV, PDF
    json_rep = client.get(f"/api/v1/reports/{dataset_id}/json")
    assert json_rep.status_code == 200
    assert "platform" in json_rep.json()

    csv_rep = client.get(f"/api/v1/reports/{dataset_id}/csv")
    assert csv_rep.status_code == 200
    assert "text/csv" in csv_rep.headers["content-type"]
    assert "line_number" in csv_rep.text

    pdf_rep = client.get(f"/api/v1/reports/{dataset_id}/pdf")
    assert pdf_rep.status_code == 200
    assert pdf_rep.headers["content-type"] == "application/pdf"
    assert len(pdf_rep.content) > 1000 # Valid non-empty PDF bytes
