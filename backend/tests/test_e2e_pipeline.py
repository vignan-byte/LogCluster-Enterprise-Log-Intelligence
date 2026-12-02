import io
import pytest
from fastapi.testclient import TestClient
from app.main import app
from auth_helper import authenticate_client

client = TestClient(app)
authenticate_client(client)

def test_full_e2e_log_lifecycle():
    # 1. Prepare raw custom log stream
    sample_content = (
        "2026-11-22 10:00:01 [auth] INFO User alice logged in from 192.168.1.1\n"
        "2026-11-22 10:00:02 [auth] INFO User bob logged in from 192.168.1.2\n"
        "2026-11-22 10:00:03 [auth] INFO User charlie logged in from 192.168.1.3\n"
        "2026-11-22 10:00:04 [auth] ERROR Invalid password attempt for root from 203.0.113.5\n"
        "2026-11-22 10:00:05 [auth] CRITICAL Exploit payload injection attempt /etc/shadow\n"
    )
    file_bytes = io.BytesIO(sample_content.encode("utf-8"))

    # 2. Upload dataset via API
    upload_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("custom_audit.log", file_bytes, "text/plain")},
        data={"name": "E2E Custom Audit Test"}
    )
    assert upload_res.status_code == 201
    ds = upload_res.json()
    ds_id = ds["id"]
    assert ds["total_lines"] == 5
    assert ds["parsed_count"] == 5

    # 3. Retrieve logs
    logs_res = client.get(f"/api/v1/logs/{ds_id}")
    assert logs_res.status_code == 200
    assert logs_res.json()["total"] == 5

    # 4. Run DBSCAN clustering
    dbscan_res = client.post(
        f"/api/v1/clustering/{ds_id}/run",
        json={"algorithm": "dbscan", "eps": 0.4, "min_samples": 2}
    )
    assert dbscan_res.status_code == 200
    assert "noise_count" in dbscan_res.json()

    # 5. Run LOF Anomaly detection
    lof_res = client.post(
        f"/api/v1/anomalies/{ds_id}/run",
        json={"algorithm": "lof", "n_neighbors": 2, "contamination": 0.2}
    )
    assert lof_res.status_code == 200
    assert lof_res.json()["anomalies_detected"] >= 1

    # 6. Delete dataset and verify cascade
    del_res = client.delete(f"/api/v1/datasets/{ds_id}")
    assert del_res.status_code == 204

    # Verify 404 after deletion
    check_res = client.get(f"/api/v1/datasets/{ds_id}")
    assert check_res.status_code == 404
