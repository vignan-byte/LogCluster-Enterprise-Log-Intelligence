"""
LogCluster V6.1.0 — Production Reliability Regression Suite
Reproduces and validates fixes for SQLite self-locking, hosted worker lifecycle,
job queue state transitions, bounded JSON summaries, migrations, and ML edge cases.
Uses real file-backed SQLite databases and independent SQLAlchemy sessions.
"""
import os
import json
import time
import uuid
import signal
import tempfile
import threading
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.release import get_release_manifest
from app.db.session import SessionLocal, engine, create_configured_engine
from app.db.migrations import run_db_migrations, recover_interrupted_jobs, get_current_revision
from app.models.dataset import Dataset
from app.models.experiment import MLExperiment
from app.models.log_record import LogRecord
from app.models.job import ProcessingJob, WorkerHeartbeat
from app.models.versioned_results import ClusterAssignment, AnomalyResult, ProjectionResult
from app.services.dataset_service import DatasetService
from app.services.job_service import JobService, JobConflictError, build_bounded_result_summary
from app.services.ml_service import MLService
from app.services.sample_generator import generate_synthetic_ecommerce_json
from app.schemas.clustering import ClusteringRequest
from app.worker import LogClusterWorker
from app.main import app


def _seed_ecommerce_dataset(name: str = "Reliability E-Commerce", n_logs: int = 250) -> str:
    db = SessionLocal()
    try:
        ds_id = str(uuid.uuid4())
        fd, path = tempfile.mkstemp(suffix=".jsonl", prefix="lc_rel_")
        os.close(fd)
        with open(path, "w", encoding="utf-8") as f:
            f.write(generate_synthetic_ecommerce_json(n_logs))
        ds = Dataset(
            id=ds_id,
            name=name,
            original_filename=os.path.basename(path),
            file_path=path,
            file_size_bytes=os.path.getsize(path),
            format_type="json",
            status="PENDING",
        )
        db.add(ds)
        db.commit()
        db.refresh(ds)
        DatasetService.ingest_file(db, ds, batch_size=200)
        return ds_id
    finally:
        db.close()


def _wait_for_job_terminal(job_id: str, timeout_s: float = 20.0):
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        st = JobService.get_job_status(job_id)
        if st and st["status"] in ("COMPLETED", "FAILED", "CANCELLED"):
            return st
        time.sleep(0.1)
    return JobService.get_job_status(job_id)


def _clear_active_jobs():
    db = SessionLocal()
    try:
        db.query(ProcessingJob).filter(ProcessingJob.status.in_(["QUEUED", "RUNNING"])).update(
            {"status": "CANCELLED", "completed_at": datetime.utcnow()},
            synchronize_session=False,
        )
        db.commit()
    finally:
        db.close()


@pytest.fixture(autouse=True)
def _isolate_worker_and_jobs():
    _clear_active_jobs()
    yield
    _clear_active_jobs()


# 1 & 35. Fresh checkout DB initialization & test DB isolation
def test_01_fresh_db_init_and_test_isolation():
    assert "logcluster_test" in settings.DATABASE_URL or "logcluster_test" in str(engine.url)
    assert not str(engine.url).endswith("backend/logcluster.db")
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        fresh_path = f.name
    try:
        fresh_url = f"sqlite:///{fresh_path.replace(os.sep, '/')}"
        run_db_migrations(db_url=fresh_url)
        rev = get_current_revision(db_url=fresh_url)
        assert rev == "0006_v62_security_and_isolation"
        eng = create_configured_engine(fresh_url)
        eng.dispose()
    finally:
        if os.path.exists(fresh_path):
            os.remove(fresh_path)


# 2. Required fixture availability
def test_02_required_fixtures_present():
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    for rel in [
        os.path.join("data", "samples", "regression_500.log"),
        os.path.join("data", "samples", "regression_500.jsonl"),
        os.path.join("data", "samples", "regression_500_manifest.json"),
        os.path.join("backend", "tests", "fixtures", "apache_combined.log"),
        os.path.join("backend", "tests", "fixtures", "syslog_systemd.log"),
    ]:
        assert os.path.exists(os.path.join(repo_root, rel)), f"Missing required fixture: {rel}"


# 3, 4, 28, 32, 33. Hosted worker startup, heartbeat, migration revision, graceful shutdown, no orphan threads
def test_03_hosted_worker_lifespan_heartbeat_and_graceful_shutdown(monkeypatch):
    monkeypatch.setenv("LOGCLUSTER_HOSTED_WORKER", "1")
    before_threads = {t.ident for t in threading.enumerate()}
    prev_sigint = signal.getsignal(signal.SIGINT)

    with TestClient(app) as client:
        # Wait briefly for hosted worker heartbeat
        hb_ok = False
        for _ in range(30):
            info = client.get("/api/v1/system/info").json()
            if info["runtime"]["worker_status"] == "ONLINE":
                hb_ok = True
                break
            time.sleep(0.15)
        assert hb_ok, "Hosted worker failed to register ACTIVE heartbeat"
        assert info["status"] == "HEALTHY"
        assert info["runtime"]["hosted_worker_mode"] is True
        assert "hosted_worker" in info["runtime"]["worker_mode"]
        assert info["database_schema_revision"] == get_current_revision()
        assert info["database_schema_revision"] == "0006_v62_security_and_isolation"
        # Signal handlers must NOT be overwritten by hosted worker
        assert signal.getsignal(signal.SIGINT) == prev_sigint

        ready = client.get("/api/v1/ready")
        assert ready.status_code == 200
        assert ready.json()["status"] == "READY"

    # After TestClient exit, hosted worker thread must have joined cleanly
    time.sleep(0.2)
    after_threads = {t.name for t in threading.enumerate() if t.ident not in before_threads and t.is_alive()}
    assert "hosted-job-worker" not in after_threads

    db = SessionLocal()
    try:
        hosted_hbs = db.query(WorkerHeartbeat).filter(WorkerHeartbeat.worker_id.like("hosted-worker-%")).all()
        assert len(hosted_hbs) >= 1
        assert any(h.status == "STOPPED" for h in hosted_hbs)
    finally:
        db.close()


# 30. Degraded health status when hosted worker is unavailable
def test_04_degraded_health_when_hosted_worker_unavailable(monkeypatch):
    monkeypatch.setenv("LOGCLUSTER_HOSTED_WORKER", "1")
    # Mark all existing heartbeats stopped/stale
    db = SessionLocal()
    try:
        db.query(WorkerHeartbeat).update({"status": "STOPPED"}, synchronize_session=False)
        db.commit()
    finally:
        db.close()

    # Use raw TestClient without entering lifespan so hosted worker is offline
    client = TestClient(app)
    info = client.get("/api/v1/system/info").json()
    assert info["status"] == "DEGRADED"
    assert info["runtime"]["worker_status"] == "OFFLINE"

    diag = client.post("/api/v1/system/diagnostics/run").json()
    assert diag["overall_status"] == "DEGRADED"

    ready = client.get("/api/v1/ready")
    assert ready.status_code == 503
    assert ready.json()["status"] == "NOT_READY"


# 5, 6, 15, 34. Queued acquisition, SQLite persistence without self-locking, real background K-Means
def test_05_background_kmeans_no_sqlite_self_locking():
    ds_id = _seed_ecommerce_dataset("Self-Lock Test", n_logs=300)
    worker = LogClusterWorker(worker_id="test-km-worker", poll_interval=0.1, register_signals=False)
    t = threading.Thread(target=worker.run_loop, daemon=True)
    t.start()
    try:
        job_id = JobService.submit_task(
            "CLUSTERING",
            ds_id,
            payload={
                "algorithm": "kmeans",
                "n_clusters": 5,
                "feature_type": "word_tfidf",
                "max_features": 500,
                "random_state": 42,
            },
        )
        final = _wait_for_job_terminal(job_id, timeout_s=25.0)
        assert final["status"] == "COMPLETED", f"KMeans background failed: {final}"
        assert final["progress"] == 1.0
        assert final["result"]["n_clusters"] == 5

        db = SessionLocal()
        try:
            exp = db.query(MLExperiment).filter(MLExperiment.dataset_id == ds_id, MLExperiment.is_active == True).first()
            assert exp is not None
            count_ca = db.query(ClusterAssignment).filter(ClusterAssignment.experiment_id == exp.id).count()
            assert count_ca == 300
        finally:
            db.close()
    finally:
        worker.request_stop()
        t.join(timeout=5.0)


# 7, 8, 9, 10, 11, 12. Real background execution for MiniBatch, DBSCAN, IsoForest, LOF, SVD, PCA
@pytest.mark.parametrize(
    "job_type,payload",
    [
        ("CLUSTERING", {"algorithm": "minibatch_kmeans", "n_clusters": 4, "batch_size": 128, "random_state": 42}),
        ("CLUSTERING", {"algorithm": "dbscan", "eps": 0.4, "min_samples": 3}),
        ("ANOMALY_DETECTION", {"algorithm": "isolation_forest", "contamination": 0.08, "random_state": 42}),
        ("ANOMALY_DETECTION", {"algorithm": "lof", "n_neighbors": 10, "contamination": 0.08}),
        ("VISUALIZATION", {"method": "svd", "random_state": 42}),
        ("VISUALIZATION", {"method": "pca", "random_state": 42}),
    ],
)
def test_06_all_ml_algorithms_background_execution(job_type, payload):
    ds_id = _seed_ecommerce_dataset(f"BG-{job_type}", n_logs=150)
    job_id = JobService.submit_task(job_type, ds_id, payload=payload)
    final = _wait_for_job_terminal(job_id, timeout_s=25.0)
    assert final["status"] == "COMPLETED", f"{job_type} failed: {final}"
    assert final["progress"] == 1.0
    assert isinstance(final["result"], dict)
    assert "experiment_id" in final["result"]


# 13 & 14. Background ingestion & background report execution
def test_07_background_ingestion_and_report_execution():
    fd, path = tempfile.mkstemp(suffix=".jsonl", prefix="lc_ingest_")
    os.close(fd)
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(generate_synthetic_ecommerce_json(120))
        db = SessionLocal()
        ds = DatasetService.create_dataset_record(db, "BG Ingest", "bg.jsonl", path, os.path.getsize(path), "json")
        ds_id = ds.id
        db.close()

        ingest_job = JobService.submit_task("DATASET_INGESTION", ds_id, payload={"batch_size": 50})
        st_ing = _wait_for_job_terminal(ingest_job, timeout_s=20.0)
        assert st_ing["status"] == "COMPLETED"

        db = SessionLocal()
        ds_after = db.query(Dataset).filter(Dataset.id == ds_id).first()
        assert ds_after.status == "READY"
        assert ds_after.parsed_count == 120
        db.close()

        rep_job = JobService.submit_task("REPORT_GENERATION", ds_id, payload={})
        st_rep = _wait_for_job_terminal(rep_job, timeout_s=20.0)
        assert st_rep["status"] == "COMPLETED"
        assert st_rep["result"]["dataset"]["id"] == ds_id
    finally:
        if os.path.exists(path):
            os.remove(path)


# 16. Valid structured job result serialization (never truncated mid-JSON)
def test_08_bounded_valid_json_result_serialization():
    huge = {
        "dataset_id": "ds-1",
        "experiment_id": "exp-1",
        "method": "svd",
        "total_points": 2000,
        "points": [{"id": str(i), "x": float(i), "y": float(i), "message_preview": "X" * 120} for i in range(500)],
    }
    serialized = build_bounded_result_summary(huge, max_bytes=7500)
    assert serialized is not None
    assert len(serialized.encode("utf-8")) <= 7500
    parsed = json.loads(serialized)  # Must never raise JSONDecodeError
    assert parsed["experiment_id"] == "exp-1"
    assert parsed["total_points"] == 2000


# 17, 18, 19, 27. Repeated jobs on same dataset, concurrent duplicate submission, multiple queued datasets, dataset isolation
def test_09_repeated_concurrent_duplicate_and_dataset_isolation():
    ds_a = _seed_ecommerce_dataset("Isolation-A", n_logs=80)
    ds_b = _seed_ecommerce_dataset("Isolation-B", n_logs=90)

    # Concurrent duplicate submission for SAME dataset + job_type: exactly 1 succeeds, others get JobConflictError
    worker = LogClusterWorker(worker_id="test-multi-worker", poll_interval=0.1, register_signals=False)
    # Do NOT start worker yet so jobs remain QUEUED during race test
    outcomes = []

    def _try_submit():
        try:
            jid = JobService.submit_task("CLUSTERING", ds_a, payload={"algorithm": "kmeans", "n_clusters": 3})
            outcomes.append(("OK", jid))
        except JobConflictError as e:
            outcomes.append(("CONFLICT", str(e)))

    # Manually insert queued job under hosted flag so embedded thread doesn't immediately clear it
    old_flag = os.environ.get("LOGCLUSTER_HOSTED_WORKER")
    os.environ["LOGCLUSTER_HOSTED_WORKER"] = "1"
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            futs = [pool.submit(_try_submit) for _ in range(4)]
            for f in futs:
                f.result()

        ok_jobs = [o for o in outcomes if o[0] == "OK"]
        conflicts = [o for o in outcomes if o[0] == "CONFLICT"]
        assert len(ok_jobs) == 1
        assert len(conflicts) == 3

        # Multiple queued jobs across different datasets succeed concurrently
        job_b = JobService.submit_task("CLUSTERING", ds_b, payload={"algorithm": "kmeans", "n_clusters": 4})
        assert job_b != ok_jobs[0][1]

        t = threading.Thread(target=worker.run_loop, daemon=True)
        t.start()
        try:
            st_a = _wait_for_job_terminal(ok_jobs[0][1], timeout_s=25.0)
            st_b = _wait_for_job_terminal(job_b, timeout_s=25.0)
            assert st_a["status"] == "COMPLETED"
            assert st_b["status"] == "COMPLETED"
        finally:
            worker.request_stop()
            t.join(timeout=5.0)

        # Repeated job on ds_a succeeds after first finishes (never permanently blocked!)
        os.environ["LOGCLUSTER_HOSTED_WORKER"] = "0"
        job_a2 = JobService.submit_task("CLUSTERING", ds_a, payload={"algorithm": "kmeans", "n_clusters": 3})
        st_a2 = _wait_for_job_terminal(job_a2, timeout_s=25.0)
        assert st_a2["status"] == "COMPLETED"

        db = SessionLocal()
        try:
            exps_a = db.query(MLExperiment).filter(MLExperiment.dataset_id == ds_a, MLExperiment.task_type == "CLUSTERING").all()
            exps_b = db.query(MLExperiment).filter(MLExperiment.dataset_id == ds_b, MLExperiment.task_type == "CLUSTERING").all()
            assert len(exps_a) == 2
            assert len(exps_b) == 1
            assert sum(1 for e in exps_a if e.is_active) == 1
        finally:
            db.close()
    finally:
        if old_flag is None:
            os.environ.pop("LOGCLUSTER_HOSTED_WORKER", None)
        else:
            os.environ["LOGCLUSTER_HOSTED_WORKER"] = old_flag


# 20 & 21. Cancellation before acquisition & during computation
def test_10_cancellation_before_and_during_execution(monkeypatch):
    monkeypatch.setenv("LOGCLUSTER_HOSTED_WORKER", "1")
    ds_id = _seed_ecommerce_dataset("Cancel-DS", n_logs=60)
    j_before = JobService.submit_task("CLUSTERING", ds_id, payload={"algorithm": "kmeans", "n_clusters": 3})
    assert JobService.cancel_job(j_before) is True
    st = JobService.get_job_status(j_before)
    assert st["status"] == "CANCELLED"

    # Cancellation during inline computation
    monkeypatch.setenv("LOGCLUSTER_HOSTED_WORKER", "0")
    def slow_cb(progress_callback=None):
        for i in range(1, 20):
            if progress_callback:
                progress_callback(i * 5, f"Working step {i}")
            time.sleep(0.05)
        return {"ok": True}

    j_during = JobService.submit_job(slow_cb, job_type="CANCEL_DURING", dataset_id=ds_id)
    time.sleep(0.15)
    assert JobService.cancel_job(j_during) is True
    final = _wait_for_job_terminal(j_during, timeout_s=10.0)
    assert final["status"] == "CANCELLED"


# 22 & 23. Failed-job retry & retry exhaustion
def test_11_failed_job_retry_and_exhaustion(monkeypatch):
    monkeypatch.setenv("LOGCLUSTER_HOSTED_WORKER", "1")
    ds_id = _seed_ecommerce_dataset("Retry-DS", n_logs=60)
    # Deterministic failure (ValueError / unsupported algo -> not retryable, marks FAILED immediately)
    j_bad = JobService.submit_task("CLUSTERING", ds_id, payload={"algorithm": "nonexistent_algo"}, max_retries=1)
    w = LogClusterWorker(worker_id="retry-worker", register_signals=False)
    w.run_single_job(j_bad)
    st_bad = JobService.get_job_status(j_bad)
    assert st_bad["status"] == "FAILED"

    # Transient failure retry -> succeeds after retry exhaustion test
    calls = {"n": 0}
    def flaky_task(progress_callback=None):
        calls["n"] += 1
        if calls["n"] < 2:
            raise RuntimeError("Transient simulated failure")
        return {"recovered": True}

    j_flaky = JobService.submit_job(flaky_task, job_type="RETRY_INLINE", dataset_id=ds_id, max_retries=2)
    st_flaky = _wait_for_job_terminal(j_flaky, timeout_s=10.0)
    assert st_flaky["status"] == "COMPLETED"
    assert st_flaky["retry_count"] == 1

    def always_fails(progress_callback=None):
        raise RuntimeError("Persistent simulated failure")

    j_exhaust = JobService.submit_job(always_fails, job_type="EXHAUST_INLINE", dataset_id=ds_id, max_retries=1)
    st_exhaust = _wait_for_job_terminal(j_exhaust, timeout_s=10.0)
    assert st_exhaust["status"] == "FAILED"
    assert st_exhaust["retry_count"] == 1


# 24, 25, 26. Expired lease recovery, stale worker fencing, previous active experiment preserved after failure
def test_12_previous_active_experiment_preserved_on_failure_and_stale_fencing():
    ds_id = _seed_ecommerce_dataset("Preserve-DS", n_logs=80)
    db = SessionLocal()
    try:
        good_res = MLService.run_clustering(
            db, ds_id, ClusteringRequest(algorithm="kmeans", n_clusters=4, random_state=42)
        )
        good_exp_id = good_res.experiment_id

        # Trigger a failing clustering run (unsupported algorithm)
        with pytest.raises(ValueError):
            MLService.run_clustering(
                db, ds_id, ClusteringRequest(algorithm="invalid_algo", n_clusters=4)
            )

        # Previous active experiment MUST still be active!
        active_exp = db.query(MLExperiment).filter(
            MLExperiment.dataset_id == ds_id,
            MLExperiment.task_type == "CLUSTERING",
            MLExperiment.is_active == True,
        ).first()
        assert active_exp is not None
        assert active_exp.id == good_exp_id
    finally:
        db.close()


# 29 & 31. Restart recovery preserves QUEUED durable jobs, spares live worker jobs, shuts down cleanly during active work
def test_13_restart_recovery_preserves_durable_queued_and_spares_live_worker():
    db = SessionLocal()
    try:
        ds_id = "ds-restart-v61"
        live_worker_id = "healthy-peer-worker"
        db.merge(WorkerHeartbeat(
            worker_id=live_worker_id,
            hostname="host",
            pid=99999,
            last_heartbeat=datetime.utcnow(),
            status="ACTIVE",
            started_at=datetime.utcnow(),
        ))
        j_queued = ProcessingJob(
            id="durable-q-" + uuid.uuid4().hex[:8],
            dataset_id=ds_id + "-q",
            job_type="CLUSTERING",
            execution_mode="DURABLE_QUEUE",
            status="QUEUED",
            payload_json='{"algorithm":"kmeans"}',
            started_at=datetime.utcnow(),
        )
        j_live = ProcessingJob(
            id="durable-live-" + uuid.uuid4().hex[:8],
            dataset_id=ds_id + "-live",
            job_type="CLUSTERING",
            execution_mode="DURABLE_QUEUE",
            status="RUNNING",
            worker_id=live_worker_id,
            lease_timeout=datetime.utcnow() + timedelta(seconds=50),
            payload_json='{"algorithm":"kmeans"}',
            started_at=datetime.utcnow(),
        )
        j_orphan = ProcessingJob(
            id="durable-orphan-" + uuid.uuid4().hex[:8],
            dataset_id=ds_id + "-orphan",
            job_type="CLUSTERING",
            execution_mode="DURABLE_QUEUE",
            status="RUNNING",
            worker_id="dead-worker-0",
            lease_timeout=datetime.utcnow() - timedelta(seconds=20),
            fencing_token=1,
            retry_count=0,
            max_retries=2,
            payload_json='{"algorithm":"kmeans"}',
            started_at=datetime.utcnow(),
        )
        db.add_all([j_queued, j_live, j_orphan])
        db.commit()

        recover_interrupted_jobs(db, preserve_queued=True)

        q_after = db.query(ProcessingJob).filter(ProcessingJob.id == j_queued.id).first()
        live_after = db.query(ProcessingJob).filter(ProcessingJob.id == j_live.id).first()
        orphan_after = db.query(ProcessingJob).filter(ProcessingJob.id == j_orphan.id).first()

        assert q_after.status == "QUEUED"
        assert live_after.status == "RUNNING"
        assert live_after.worker_id == live_worker_id
        assert orphan_after.status == "QUEUED"
        assert orphan_after.retry_count == 1
        assert orphan_after.fencing_token == 2
    finally:
        db.query(ProcessingJob).filter(ProcessingJob.dataset_id.like(f"{ds_id}%")).delete(synchronize_session=False)
        db.query(WorkerHeartbeat).filter(WorkerHeartbeat.worker_id == "healthy-peer-worker").delete(synchronize_session=False)
        db.commit()
        db.close()


# ML Reliability edge cases (empty, small n < k, identical feature vectors, LOF)
def test_14_ml_edge_cases_empty_small_and_identical_vectors():
    from app.ml.features.vectorizer import LogFeatureExtractor
    from app.ml.anomaly.local_outlier_factor import LOFDetector

    # 1. Empty text collection rejected cleanly
    with pytest.raises(ValueError):
        LogFeatureExtractor().fit_transform([])

    # 2. Small dataset where n_samples (3) < n_clusters (5) adjusts gracefully
    db = SessionLocal()
    try:
        ds_small = _seed_ecommerce_dataset("Small-3-Logs", n_logs=3)
        res_small = MLService.run_clustering(
            db, ds_small, ClusteringRequest(algorithm="kmeans", n_clusters=5, random_state=42)
        )
        assert 1 <= res_small.n_clusters <= 3
        assert len(res_small.cluster_summaries) == res_small.n_clusters
        assert "Adjusted n_clusters" in (res_small.metrics_notes or "")

        # 3. Identical feature vectors in LOF produce uniform scores and zero warnings
        recs = [
            LogRecord(
                id=f"id-{i}",
                dataset_id="ds-ident",
                line_number=i,
                raw_text="2026-12-01 INFO svc: Heartbeat check ok",
                cleaned_text="heartbeat check ok",
                template="Heartbeat check ok",
                message="Heartbeat check ok",
                level="INFO",
                service="svc",
            )
            for i in range(1, 25)
        ]
        X_ident = LogFeatureExtractor(max_features=50).fit_transform([r.cleaned_text for r in recs])
        lof_res = LOFDetector(n_neighbors=10, contamination=0.05).fit_predict(X_ident, recs)
        assert lof_res["anomalies_detected"] == 0
        assert all(s == 0.0 for s in lof_res["anomaly_scores"])
    finally:
        db.close()


# 29 & HTTP retry endpoint verification
def test_15_http_retry_and_shutdown_during_active_execution(monkeypatch):
    monkeypatch.setenv("LOGCLUSTER_HOSTED_WORKER", "1")
    ds_id = _seed_ecommerce_dataset("HTTP-Retry-Shutdown", n_logs=100)

    # Verify HTTP retry endpoint creates a new queued job from a failed durable job
    db = SessionLocal()
    failed_id = str(uuid.uuid4())
    db.add(ProcessingJob(
        id=failed_id,
        dataset_id=ds_id,
        job_type="CLUSTERING",
        execution_mode="DURABLE_QUEUE",
        status="FAILED",
        progress=20,
        error_message="Simulated prior failure",
        payload_json='{"algorithm":"kmeans","n_clusters":4,"random_state":42}',
        started_at=datetime.utcnow(),
        completed_at=datetime.utcnow(),
    ))
    db.commit()
    db.close()

    with TestClient(app) as client:
        from auth_helper import authenticate_client
        authenticate_client(client)
        # Grant dataset ownership to the test analyst session
        me = client.get("/api/v1/auth/me").json()
        db_own = SessionLocal()
        ds_row = db_own.query(Dataset).filter(Dataset.id == ds_id).first()
        ds_row.owner_id = me["id"]
        db_own.commit()
        db_own.close()
        retry_res = client.post(f"/api/v1/jobs/{failed_id}/retry")
        assert retry_res.status_code == 202
        new_job_id = retry_res.json()["job_id"]
        assert new_job_id != failed_id

        final = _wait_for_job_terminal(new_job_id, timeout_s=25.0)
        assert final["status"] == "COMPLETED"

        # Now start a job right before shutdown to verify bounded shutdown during active execution
        _ = client.post(
            f"/api/v1/visualizations/{ds_id}/run?background=true",
            json={"method": "svd", "random_state": 42},
        )
    # Exiting TestClient context triggers worker.request_stop() + join() cleanly without hanging
    assert getattr(app.state, "hosted_worker_active", False) is False

