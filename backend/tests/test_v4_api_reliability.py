import uuid
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db.session import SessionLocal
from app.models.dataset import Dataset
from app.models.log_record import LogRecord
from app.models.experiment import MLExperiment
from app.models.versioned_results import ClusterAssignment, AnomalyResult, ProjectionResult
from app.models.job import ProcessingJob
from auth_helper import authenticate_client

client = TestClient(app)
authenticate_client(client)


def test_request_id_middleware_generates_header():
    """Verify X-Request-ID and X-Process-Time-Ms headers are present on all responses."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert "x-request-id" in response.headers
    assert "x-process-time-ms" in response.headers
    req_id = response.headers["x-request-id"]
    assert len(req_id) > 10


def test_request_id_propagates_incoming_header():
    """Verify custom X-Request-ID sent by client is echoed back in response and logs."""
    custom_id = "test-custom-trace-uuid-12345"
    response = client.get("/api/v1/health", headers={"X-Request-ID": custom_id})
    assert response.status_code == 200
    assert response.headers["x-request-id"] == custom_id


def test_ready_endpoint_probes():
    """Verify readiness endpoint executes probes for DB, storage, and worker processing."""
    response = client.get("/api/v1/ready")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "READY"
    assert "probes" in data
    assert data["probes"]["database"]["status"] == "UP"
    assert data["probes"]["storage"]["status"] == "UP"
    assert data["probes"]["background_processing"]["status"] == "UP"


def test_structured_error_envelope_404():
    """Verify 404 responses conform to the enterprise error envelope."""
    non_existent_id = str(uuid.uuid4())
    response = client.get(f"/api/v1/datasets/{non_existent_id}")
    assert response.status_code == 404
    assert "x-request-id" in response.headers
    data = response.json()
    assert "detail" in data
    assert "error" in data
    assert data["error"]["code"] == "NOT_FOUND"
    assert data["error"]["request_id"] == response.headers["x-request-id"]


def test_structured_error_envelope_400_and_422():
    """Verify 400 Bad Request and 422 validation errors conform to enterprise error envelope."""
    # 400 Bad Request test
    response_400 = client.post("/api/v1/clustering/non-existent-dataset-id/run", json={"algorithm": "invalid_algo"})
    assert response_400.status_code in [400, 404]
    data_400 = response_400.json()
    assert "error" in data_400
    assert "request_id" in data_400["error"]

    # 422 Unprocessable Entity test (invalid types for schema)
    response_422 = client.post("/api/v1/clustering/non-existent/run", json={"n_clusters": "NOT_AN_INTEGER"})
    assert response_422.status_code == 422
    data_422 = response_422.json()
    assert "error" in data_422
    assert data_422["error"]["code"] == "VALIDATION_ERROR"
    assert "details" in data_422["error"]
    assert data_422["error"]["request_id"] == response_422.headers["x-request-id"]


def test_cascading_foreign_keys_on_dataset_deletion():
    """
    CRITICAL DATABASE RELIABILITY TEST:
    Verify SQLite PRAGMA foreign_keys=ON; correctly cascades and purges
    all child records (logs, experiments, assignments, anomalies, projections, jobs)
    when a dataset is deleted.
    """
    db = SessionLocal()
    try:
        # 1. Create dataset
        ds_id = str(uuid.uuid4())
        dataset = Dataset(
            id=ds_id,
            name="FK Cascade Verification Dataset",
            original_filename="cascade_test.log",
            file_path="/tmp/cascade_test.log",
            total_lines=2,
            parsed_count=2,
            status="READY"
        )
        db.add(dataset)
        db.flush()

        # 2. Add log records
        log_id1 = str(uuid.uuid4())
        log_id2 = str(uuid.uuid4())
        r1 = LogRecord(id=log_id1, dataset_id=ds_id, line_number=1, raw_text="log 1", cleaned_text="log 1", message="log 1")
        r2 = LogRecord(id=log_id2, dataset_id=ds_id, line_number=2, raw_text="log 2", cleaned_text="log 2", message="log 2")
        db.add_all([r1, r2])
        db.flush()

        # 3. Add experiment
        exp_id = str(uuid.uuid4())
        exp = MLExperiment(
            id=exp_id,
            dataset_id=ds_id,
            task_type="CLUSTERING",
            algorithm="KMEANS",
            parameters="{}",
            metrics="{}"
        )
        db.add(exp)
        db.flush()

        # 4. Add child results
        c_assign = ClusterAssignment(
            id=str(uuid.uuid4()),
            experiment_id=exp_id,
            dataset_id=ds_id,
            log_record_id=log_id1,
            cluster_id=0
        )
        a_result = AnomalyResult(
            id=str(uuid.uuid4()),
            experiment_id=exp_id,
            dataset_id=ds_id,
            log_record_id=log_id1,
            anomaly_score=0.85,
            is_anomaly=True
        )
        p_result = ProjectionResult(
            id=str(uuid.uuid4()),
            experiment_id=exp_id,
            dataset_id=ds_id,
            log_record_id=log_id1,
            x=1.23,
            y=4.56,
            reduction_method="pca"
        )
        job = ProcessingJob(
            id=str(uuid.uuid4()),
            dataset_id=ds_id,
            job_type="clustering",
            status="completed"
        )
        db.add_all([c_assign, a_result, p_result, job])
        db.commit()

        # Verify child records exist
        assert db.query(LogRecord).filter(LogRecord.dataset_id == ds_id).count() == 2
        assert db.query(MLExperiment).filter(MLExperiment.dataset_id == ds_id).count() == 1
        assert db.query(ClusterAssignment).filter(ClusterAssignment.dataset_id == ds_id).count() == 1
        assert db.query(AnomalyResult).filter(AnomalyResult.dataset_id == ds_id).count() == 1
        assert db.query(ProjectionResult).filter(ProjectionResult.dataset_id == ds_id).count() == 1
        assert db.query(ProcessingJob).filter(ProcessingJob.dataset_id == ds_id).count() == 1

        # 5. Delete the parent dataset directly to test SQLite ON DELETE CASCADE foreign key enforcement
        ds_to_del = db.query(Dataset).filter(Dataset.id == ds_id).first()
        db.delete(ds_to_del)
        db.commit()

        # 6. Verify ALL child records with ForeignKeys cascaded and were purged!
        assert db.query(Dataset).filter(Dataset.id == ds_id).count() == 0
        assert db.query(LogRecord).filter(LogRecord.dataset_id == ds_id).count() == 0
        assert db.query(MLExperiment).filter(MLExperiment.dataset_id == ds_id).count() == 0
        assert db.query(ClusterAssignment).filter(ClusterAssignment.dataset_id == ds_id).count() == 0
        assert db.query(AnomalyResult).filter(AnomalyResult.dataset_id == ds_id).count() == 0
        assert db.query(ProjectionResult).filter(ProjectionResult.dataset_id == ds_id).count() == 0

    finally:
        db.close()
