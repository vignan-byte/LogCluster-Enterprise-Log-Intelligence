# LogCluster V4.0 — Critical Defect Resolution Report

## 1. Defect Register & Resolution Status

| Defect ID | Affected Component | Severity | Root Cause Analysis | Remediation Strategy | Verification Test |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **ISSUE-01** | `backend/alembic/` | HIGH | SQLite lacked versioned migrations for durable worker fields; startup invoked unversioned metadata calls. | Created migration `0002_durable_job_worker.py` adding `phase`, `worker_id`, `lease_timeout`, `retry_count`, `WorkerHeartbeat`. | `test_alembic_upgrade_head_on_fresh_db` |
| **ISSUE-02** | `backend/app/db/session.py` | HIGH | SQLite silently disables foreign key checks by default. Deleting datasets left orphaned records in child tables. | Enforced `@event.listens_for(Engine, "connect")` executing `PRAGMA foreign_keys=ON;`. Added `db.flush()` before bulk inserts. | `test_cascading_foreign_keys_on_dataset_deletion` |
| **ISSUE-03** | `frontend/package.json` | MEDIUM | `npm audit` reported 4 vulnerabilities (3 moderate, 1 high) in `esbuild` and `react-router`. | Upgraded `react-router-dom` to `^6.29.0` and `vite` to `^8.3.8`. Resolved dependency trees. | `npm audit` returned 0 vulnerabilities |
| **ISSUE-04** | `backend/app/ml/preprocessing/` | HIGH | Sanitization only ran on `cleaned_text` for ML; `raw_text` in database retained raw passwords, tokens, and paths. | Integrated `LogCleaner.redact_secrets()` into all parsers before creating `ParsedLogRecord` and DB models. | `test_scenario_d_credential_and_path_sanitization` |
| **ISSUE-05** | `backend/app/worker.py` | HIGH | Expensive ML tasks ran on synchronous request threads; server restarts silently lost running jobs. | Built standalone worker process with atomic leasing, heartbeats, dead-lease recovery, and cooperative cancellation. | `test_v4_worker_resilience.py` (4 tests) |
| **ISSUE-06** | `backend/app/main.py` | MEDIUM | Errors returned ad-hoc strings without trace identifiers; 500 errors could leak trace info or return unformatted JSON. | Implemented `RequestIDMiddleware` and structured exception handlers for 400, 404, 422, and 500 with `X-Request-ID`. | `test_v4_api_reliability.py` |
| **ISSUE-07** | `backend/app/ml/evaluation/` | MEDIUM | Model evaluation was limited to unsupervised internal metrics (Silhouette) without validation of anomaly detection accuracy. | Built `SyntheticBenchmarkDatasetGenerator` and `SupervisedAnomalyEvaluator` computing Precision, Recall, F1, ROC-AUC, FPR. | `test_v4_ml_benchmarks.py` |
| **ISSUE-08** | `backend/app/ml/clustering/` | MEDIUM | DBSCAN $O(N^2)$ distance matrix and dense conversions risked memory exhaustion at 50,000+ log lines. | Implemented adaptive core-sample nearest neighbor approximation with 10k sample fitting and chunked $k$-NN assignment. | 100k Benchmark Script (`scripts/benchmark.py`) |
| **ISSUE-09** | `frontend/src/components/Sidebar.tsx` | LOW | Sidebar width was fixed at 256px, causing screen clipping and horizontal overflow on tablet and mobile viewports. | Built responsive mobile drawer with backdrop overlay, close button, and hamburger menu toggle in Navbar. | Verified at 1440, 1024, 768, 390px |
| **ISSUE-10** | `scripts/` | MEDIUM | Lack of automated release validation; manual packaging included temporary databases and virtual environment files. | Built `scripts/package_v4_release.py` with clean-build extraction, migration execution, and full pytest pass gate. | Automated clean extract verification passed |

---

## 2. In-Depth Technical Post-Mortem

### Defect 2.1: SQLite Foreign Key Constraints & ORM Bulk Insertion Failure
- **Symptom**: Activating `PRAGMA foreign_keys=ON;` immediately caused `IntegrityError: FOREIGN KEY constraint failed` on `ClusterAssignment`, `AnomalyResult`, and `ProjectionResult` during pipeline runs.
- **Root Cause**: `db.add(experiment)` places the experiment in SQLAlchemy's pending identity map without executing SQL `INSERT`. When `db.bulk_save_objects(assignments)` was called, SQLAlchemy issued raw bulk SQL statements directly to the database. Because `experiment.id` did not yet exist in SQLite's `ml_experiments` table, SQLite rejected the insert.
- **Resolution**: Added `db.flush()` immediately after `db.add(experiment)` in `ml_service.py` across clustering, anomaly detection, and dimensionality reduction workflows.

### Defect 2.2: Memory Management & Truncated SVD Visualization Payload
- **Symptom**: Rendering 100,000 scatter points in browser SVG/Canvas leads to UI stutter, browser tab crashes, and massive JSON payloads (20+ MB).
- **Root Cause**: Unbounded point dictionary generation in `reduce_svd`.
- **Resolution**: SVD fits directly on the full sparse CSR matrix ($100,000 \times 1,000$), preserving mathematical integrity and explained variance calculations. For the visualization payload, a stratified sample of up to 5,000 points is selected, prioritizing all flagged anomalies so they remain visible to the security analyst.
