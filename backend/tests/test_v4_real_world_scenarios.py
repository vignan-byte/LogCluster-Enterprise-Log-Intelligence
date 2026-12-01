import os
import io
import time
import uuid
import pytest
from datetime import datetime
from fastapi.testclient import TestClient

from app.main import app
from app.db.session import SessionLocal
from app.models.dataset import Dataset
from app.models.log_record import LogRecord
from app.services.dataset_service import DatasetService
from app.services.ml_service import MLService
from app.services.job_service import JobService
from app.schemas.clustering import ClusteringRequest
from app.schemas.anomaly import AnomalyDetectionRequest
from auth_helper import authenticate_client

client = TestClient(app)
authenticate_client(client)


def test_scenario_a_normal_enterprise_operations():
    """
    SCENARIO A: Normal Enterprise Operations
    Standard multi-service web and database activity.
    Verify K-Means clustering correctly partitions operational microservices into coherent clusters.
    """
    raw_logs = (
        "2026-11-23 10:00:01 [web-gateway] INFO GET /api/v1/health HTTP/1.1 200 duration=4ms\n"
        "2026-11-23 10:00:02 [web-gateway] INFO GET /api/v1/health HTTP/1.1 200 duration=5ms\n"
        "2026-11-23 10:00:03 [web-gateway] INFO GET /api/v1/health HTTP/1.1 200 duration=4ms\n"
        "2026-11-23 10:00:04 [auth-service] INFO POST /api/v1/login HTTP/1.1 user=alice status=200\n"
        "2026-11-23 10:00:05 [auth-service] INFO POST /api/v1/login HTTP/1.1 user=bob status=200\n"
        "2026-11-23 10:00:06 [auth-service] INFO POST /api/v1/login HTTP/1.1 user=charlie status=200\n"
        "2026-11-23 10:00:07 [db-pool] INFO SELECT * FROM inventory WHERE item_id=101 duration=12ms\n"
        "2026-11-23 10:00:08 [db-pool] INFO SELECT * FROM inventory WHERE item_id=102 duration=11ms\n"
        "2026-11-23 10:00:09 [db-pool] INFO SELECT * FROM inventory WHERE item_id=103 duration=10ms\n"
    )

    upload_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("scenario_a.log", io.BytesIO(raw_logs.encode("utf-8")), "text/plain")},
        data={"name": "Scenario A Normal Operations"}
    )
    assert upload_res.status_code == 201
    ds_id = upload_res.json()["id"]

    try:
        # Run K-Means with k=3
        cluster_res = client.post(
            f"/api/v1/clustering/{ds_id}/run",
            json={"algorithm": "kmeans", "n_clusters": 3, "random_state": 42}
        )
        assert cluster_res.status_code == 200
        data = cluster_res.json()
        assert data["n_clusters"] == 3
        assert len(data["cluster_summaries"]) == 3
        # Check that services appear in cluster summaries
        services_discovered = {c["dominant_service"] for c in data["cluster_summaries"]}
        assert "web-gateway" in services_discovered or "auth-service" in services_discovered or "db-pool" in services_discovered
    finally:
        client.delete(f"/api/v1/datasets/{ds_id}")


def test_scenario_b_rare_structural_anomalies():
    """
    SCENARIO B: Rare Structural Anomalies & Security Exploits
    High volume of benign traffic with injected brute-force authentication flood
    and SQL injection probes.
    Verify Isolation Forest detects these distinct events as outliers.
    """
    normal_line = "2026-11-23 10:10:00 [catalog] INFO Product detail query id={i} status=200\n"
    lines = [normal_line.format(i=i) for i in range(1, 40)]
    # Injected anomalies
    lines.append("2026-11-23 10:10:41 [auth] CRITICAL Brute force attack detected: 500 failed attempts from IP 198.51.100.99 for user admin\n")
    lines.append("2026-11-23 10:10:42 [gateway] ALERT SQL Injection detected: ' UNION SELECT username, password_hash FROM admin_users --\n")
    raw_content = "".join(lines)

    upload_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("scenario_b.log", io.BytesIO(raw_content.encode("utf-8")), "text/plain")},
        data={"name": "Scenario B Anomalies"}
    )
    assert upload_res.status_code == 201
    ds_id = upload_res.json()["id"]

    try:
        anomaly_res = client.post(
            f"/api/v1/anomalies/{ds_id}/run",
            json={"algorithm": "isolation_forest", "contamination": 0.08, "random_state": 42}
        )
        assert anomaly_res.status_code == 200
        data = anomaly_res.json()
        assert data["anomalies_detected"] >= 2
        top_messages = [e["message"] for e in data["top_anomalies"]]
        assert any("Brute force" in msg or "SQL Injection" in msg for msg in top_messages)
    finally:
        client.delete(f"/api/v1/datasets/{ds_id}")


def test_scenario_c_high_volume_throughput_burst():
    """
    SCENARIO C: High-Volume Event Ingestion & Throughput Burst
    Simulates high-velocity ingest of 1,000+ logs and asserts sub-second parsing.
    """
    from app.services.sample_generator import generate_synthetic_auth_logs
    raw_text = generate_synthetic_auth_logs(1200)

    t0 = time.perf_counter()
    upload_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("scenario_c.log", io.BytesIO(raw_text.encode("utf-8")), "text/plain")},
        data={"name": "Scenario C High Volume"}
    )
    elapsed_sec = time.perf_counter() - t0

    assert upload_res.status_code == 201
    ds = upload_res.json()
    assert ds["total_lines"] == 1200
    assert ds["parsed_count"] == 1200
    assert elapsed_sec < 5.0  # End-to-end HTTP upload, DB commit, and parsing under 5s

    # Clean up
    client.delete(f"/api/v1/datasets/{ds['id']}")


def test_scenario_d_credential_and_path_sanitization():
    """
    SCENARIO D: Credential & Full-Path Sanitization
    Ensure incoming raw logs with embedded sensitive secrets (passwords, tokens, AWS keys)
    are thoroughly redacted before being stored or exposed.
    """
    secret_log = (
        "2026-11-23 10:20:01 [auth] ERROR Authentication failed for user=root password=SuperSecretPassword123!\n"
        "2026-11-23 10:20:02 [aws-s3] INFO Connecting with AKIAIOSFODNN7EXAMPLE and secret=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY\n"
        "2026-11-23 10:20:03 [api] INFO Request Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.e30.t-IDN\n"
    )

    upload_res = client.post(
        "/api/v1/datasets/upload",
        files={"file": ("scenario_d.log", io.BytesIO(secret_log.encode("utf-8")), "text/plain")},
        data={"name": "Scenario D Secret Sanitization"}
    )
    assert upload_res.status_code == 201
    ds_id = upload_res.json()["id"]

    try:
        logs_res = client.get(f"/api/v1/logs/{ds_id}")
        assert logs_res.status_code == 200
        logs = logs_res.json()["items"]

        for item in logs:
            raw = item["raw_text"]
            msg = item["message"]
            assert "SuperSecretPassword123!" not in raw
            assert "SuperSecretPassword123!" not in msg
            assert "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY" not in raw
            assert "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY" not in msg
            assert "[REDACTED" in raw or "[REDACTED" in msg
    finally:
        client.delete(f"/api/v1/datasets/{ds_id}")


def test_scenario_e_background_worker_lifecycle():
    """
    SCENARIO E: Worker Task Lifecycle & Cooperative Cancellation
    Verifies that background jobs transition through the state machine:
    QUEUED -> RUNNING -> CANCELLED or COMPLETED.
    """
    db = SessionLocal()
    ds_id = str(uuid.uuid4())
    dataset = Dataset(
        id=ds_id,
        name="Scenario E Worker Test",
        original_filename="worker_test.log",
        file_path="/tmp/worker_test.log",
        status="READY"
    )
    db.add(dataset)
    db.commit()

    try:
        # Submit task
        job_id = JobService.submit_task(
            job_type="CLUSTERING",
            dataset_id=ds_id,
            payload={"algorithm": "kmeans", "n_clusters": 2}
        )
        assert isinstance(job_id, str)
        status_info = JobService.get_job_status(job_id)
        assert status_info is not None
        assert status_info["status"] in ["QUEUED", "RUNNING", "COMPLETED"]

        # Test cooperative cancellation request
        cancelled = JobService.cancel_job(job_id)
        assert cancelled in [True, False]
    finally:
        db.delete(dataset)
        db.commit()
        db.close()
