import io
import pytest
from app.db.session import SessionLocal
from app.models.dataset import Dataset
from app.models.log_record import LogRecord
from app.models.experiment import MLExperiment
from app.models.versioned_results import ClusterAssignment, AnomalyResult, InvestigationNote, IncidentCandidate
from app.services.ml_service import MLService
from app.services.investigation_service import InvestigationService
from app.services.job_service import JobService
from app.schemas.clustering import ClusteringRequest
from app.schemas.anomaly import AnomalyDetectionRequest

def test_versioned_experiment_isolation_and_activation():
    """
    CRITICAL REQUIREMENT:
    Verify that subsequent clustering experiments do NOT delete previous results.
    Verify that activate_experiment seamlessly switches the active cached partition.
    """
    db = SessionLocal()
    try:
        # Create test dataset and log records
        ds = Dataset(name="Versioning Test Dataset", original_filename="versioning_test.log", file_path="mock/versioning_test.log", total_lines=6, status="READY")
        db.add(ds)
        db.commit()
        db.refresh(ds)

        records = [
            LogRecord(dataset_id=ds.id, line_number=1, raw_text="User alice login success", message="User alice login success", cleaned_text="User alice login success", template="User <USER> login success", level="INFO", service="auth"),
            LogRecord(dataset_id=ds.id, line_number=2, raw_text="User bob login success", message="User bob login success", cleaned_text="User bob login success", template="User <USER> login success", level="INFO", service="auth"),
            LogRecord(dataset_id=ds.id, line_number=3, raw_text="Order checkout completed #101", message="Order checkout completed #101", cleaned_text="Order checkout completed #101", template="Order checkout completed <ID>", level="INFO", service="order"),
            LogRecord(dataset_id=ds.id, line_number=4, raw_text="Order checkout completed #102", message="Order checkout completed #102", cleaned_text="Order checkout completed #102", template="Order checkout completed <ID>", level="INFO", service="order"),
            LogRecord(dataset_id=ds.id, line_number=5, raw_text="Database timeout acquiring lock", message="Database timeout acquiring lock", cleaned_text="Database timeout acquiring lock", template="Database timeout acquiring lock", level="ERROR", service="db"),
            LogRecord(dataset_id=ds.id, line_number=6, raw_text="Database timeout acquiring lock", message="Database timeout acquiring lock", cleaned_text="Database timeout acquiring lock", template="Database timeout acquiring lock", level="ERROR", service="db"),
        ]
        db.add_all(records)
        db.commit()

        # 1. Run K-Means (exp 1)
        res_km = MLService.run_clustering(db, ds.id, ClusteringRequest(algorithm="kmeans", n_clusters=3, random_state=42))
        exp_km_id = res_km.experiment_id
        assert exp_km_id is not None

        # Check that ClusterAssignment entries exist for K-Means
        assignments_km = db.query(ClusterAssignment).filter(ClusterAssignment.experiment_id == exp_km_id).all()
        assert len(assignments_km) == 6
        km_assigned_clusters = {a.log_record_id: a.cluster_id for a in assignments_km}

        # Check active experiment
        active_exp = db.query(MLExperiment).filter(MLExperiment.dataset_id == ds.id, MLExperiment.is_active == True).first()
        assert active_exp.id == exp_km_id

        # 2. Run DBSCAN (exp 2)
        res_dbscan = MLService.run_clustering(db, ds.id, ClusteringRequest(algorithm="dbscan", eps=0.5, min_samples=2))
        exp_dbscan_id = res_dbscan.experiment_id
        assert exp_dbscan_id is not None
        assert exp_dbscan_id != exp_km_id

        # Crucial check: exp 1 assignments must still exist!
        assignments_km_after = db.query(ClusterAssignment).filter(ClusterAssignment.experiment_id == exp_km_id).all()
        assert len(assignments_km_after) == 6, "K-Means assignments must NOT be deleted by DBSCAN run!"

        # And exp 2 assignments must also exist
        assignments_dbscan = db.query(ClusterAssignment).filter(ClusterAssignment.experiment_id == exp_dbscan_id).all()
        assert len(assignments_dbscan) == 6

        # Now active experiment should be DBSCAN
        active_exp2 = db.query(MLExperiment).filter(MLExperiment.dataset_id == ds.id, MLExperiment.is_active == True).first()
        assert active_exp2.id == exp_dbscan_id

        # 3. Test activation: switch active experiment back to K-Means
        act_res = MLService.activate_experiment(db, ds.id, exp_km_id)
        assert act_res.experiment_id == exp_km_id
        assert act_res.records_updated == 6

        # Verify active pointers on LogRecord reflect the restored K-Means clusters
        for rec in db.query(LogRecord).filter(LogRecord.dataset_id == ds.id).all():
            assert rec.cluster_id == km_assigned_clusters[rec.id]
            assert rec.cluster_algorithm == "kmeans"

        # 4. Clean up test dataset
        db.delete(ds)
        db.commit()
    finally:
        db.close()

def test_investigation_patterns_and_incidents():
    """Verify template frequency analysis and incident candidate grouping."""
    db = SessionLocal()
    try:
        ds = Dataset(name="Investigation Test", original_filename="investigation_test.log", file_path="mock/investigation_test.log", total_lines=7, status="READY")
        db.add(ds)
        db.commit()
        db.refresh(ds)

        # 4 frequent logs (template 1), 2 anomaly logs on auth (template 2), 1 singleton (template 3)
        records = [
            LogRecord(dataset_id=ds.id, line_number=1, raw_text="Heartbeat ping", cleaned_text="Heartbeat ping", message="Heartbeat ping", template="Heartbeat ping", level="INFO", service="health"),
            LogRecord(dataset_id=ds.id, line_number=2, raw_text="Heartbeat ping", cleaned_text="Heartbeat ping", message="Heartbeat ping", template="Heartbeat ping", level="INFO", service="health"),
            LogRecord(dataset_id=ds.id, line_number=3, raw_text="Heartbeat ping", cleaned_text="Heartbeat ping", message="Heartbeat ping", template="Heartbeat ping", level="INFO", service="health"),
            LogRecord(dataset_id=ds.id, line_number=4, raw_text="Heartbeat ping", cleaned_text="Heartbeat ping", message="Heartbeat ping", template="Heartbeat ping", level="INFO", service="health"),
            LogRecord(dataset_id=ds.id, line_number=5, raw_text="Failed password for admin", cleaned_text="Failed password for admin", message="Failed password for admin", template="Failed password for <USER>", level="ERROR", service="auth", is_anomaly=True, anomaly_score=0.92),
            LogRecord(dataset_id=ds.id, line_number=6, raw_text="Failed password for root", cleaned_text="Failed password for root", message="Failed password for root", template="Failed password for <USER>", level="ERROR", service="auth", is_anomaly=True, anomaly_score=0.95),
            LogRecord(dataset_id=ds.id, line_number=7, raw_text="Unexpected kernel crash dump", cleaned_text="Unexpected kernel crash dump", message="Unexpected kernel crash dump", template="Unexpected kernel crash dump", level="CRITICAL", service="kernel", is_anomaly=True, anomaly_score=0.99),
        ]
        db.add_all(records)
        db.commit()

        # 1. Pattern analysis
        patterns = InvestigationService.get_template_patterns(db, ds.id)
        assert patterns["total_templates"] == 3
        assert len(patterns["frequent_templates"]) == 1
        assert patterns["frequent_templates"][0]["template"] == "Heartbeat ping"
        assert patterns["frequent_templates"][0]["count"] == 4

        assert len(patterns["rare_templates"]) == 2
        rare_tpls = [r["template"] for r in patterns["rare_templates"]]
        assert "Unexpected kernel crash dump" in rare_tpls
        assert "Failed password for <USER>" in rare_tpls

        # 2. Incident candidate detection
        candidates = InvestigationService.detect_incident_candidates(db, ds.id)
        assert len(candidates) >= 1
        auth_cand = [c for c in candidates if c.service == "auth"][0]
        assert auth_cand.event_count == 2
        assert "Failed" in auth_cand.trigger_reason or "Authentication" in auth_cand.trigger_reason

        # 3. Investigation Notes CRUD
        note = InvestigationService.create_note(
            db=db,
            dataset_id=ds.id,
            title="Investigating Auth Spike",
            notes="Repeated invalid password attempts on auth service from multiple usernames.",
            review_status="INVESTIGATING",
            author="SecOps Lead"
        )
        assert note.id is not None
        assert note.review_status == "INVESTIGATING"

        # List notes
        notes_list = InvestigationService.list_notes(db, ds.id)
        assert len(notes_list) == 1
        assert notes_list[0].id == note.id

        # Update note status
        updated = InvestigationService.update_note_status(db, note.id, "CONFIRMED_ANOMALY")
        assert updated.review_status == "CONFIRMED_ANOMALY"

        # Delete note
        deleted = InvestigationService.delete_note(db, note.id)
        assert deleted == True
        assert len(InvestigationService.list_notes(db, ds.id)) == 0

        # Clean up
        db.delete(ds)
        db.commit()
    finally:
        db.close()

def test_job_service_background_execution():
    """Verify ThreadPool-based background job submission and progress tracking."""
    def dummy_task(arg1, arg2):
        return {"sum": arg1 + arg2, "status": "ok"}

    job_id = JobService.submit_job(dummy_task, "TEST_COMPUTE", 10, 25)
    assert job_id is not None

    import time
    # Allow background thread to execute
    for _ in range(20):
        status = JobService.get_job_status(job_id)
        if status and status["status"] == "COMPLETED":
            break
        time.sleep(0.05)

    final_status = JobService.get_job_status(job_id)
    assert final_status["status"] == "COMPLETED"
    assert final_status["result"]["sum"] == 35
