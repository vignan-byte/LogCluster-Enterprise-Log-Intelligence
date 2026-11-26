# LogCluster V4.0 — Internal Issue Register & Baseline Audit

**Audit Date:** November 24, 2026  
**Auditors:** LogCluster Autonomous Elite Engineering Team  
**Baseline Assessment:** 8.6 / 10  
**Target Assessment:** 10.0 / 10 (Defensible through measurement & verification)

---

## Executive Summary of Baseline Deficiencies

The comprehensive audit of LogCluster V3 revealed why external evaluators rated the platform 8.6/10 rather than 10/10. While V3 resolved superficial bugs and expanded the algorithm catalog, critical architectural, reliability, security, and performance deficiencies remain:

1. **Job Engine Reliability**: Background jobs run inside the FastAPI process on a standard `ThreadPoolExecutor`. If the web process restarts or crashes, background jobs terminate without persistence or automatic re-leasing, and there is no standalone worker process.
2. **Database Integrity & SQLite Foreign Keys**: SQLite connections do not execute `PRAGMA foreign_keys = ON;`. As a result, foreign key cascades and constraints are silently ignored by SQLite.
3. **Security Vulnerabilities**:
   - `npm audit` reports 4 vulnerabilities (3 moderate, 1 high) in `esbuild`/`vite` and `react-router-dom`.
   - Raw credentials (passwords, auth tokens, API keys) are sanitized in `cleaned_text` and templates, but `raw_text` in `LogRecord` still stores plaintext secrets in the database and API responses.
4. **Memory Footprint at Scale**: Approximate DBSCAN uses brute-force cosine distance search over large arrays, causing high memory and runtime spikes at 50,000+ logs.
5. **Machine Learning Verification**: Anomaly detection lacks ground-truth evaluation metrics (Precision, Recall, F1, ROC-AUC, PR-AUC).
6. **API Consistency**: Endpoints lack request IDs, structured error envelopes, and correlation logging.
7. **Production Deployment**: No standalone worker CLI or reliable unified Windows startup script that launches both worker and web processes.

---

## Comprehensive Issue Register

| Issue ID | Affected Component | Severity | Root Cause | Proposed Fix | Verification Method |
|:---|:---|:---:|:---|:---|:---|
| **ISSUE-01** | `JobService` / Architecture | **CRITICAL** | In-process ThreadPool execution; no dedicated worker process, no job leasing, no worker heartbeat. Process crash kills all active jobs. | Implement a dedicated worker architecture (`backend/app/worker.py`), database job leasing (`worker_id`, `lease_timeout`), heartbeat updates, automatic retry for eligible jobs, and cooperative cancellation. | Simulate worker crash and process termination; verify orphaned jobs are reclaimed or safely retried. |
| **ISSUE-02** | `app.db.session` / SQLite | **HIGH** | SQLite does not enforce foreign keys by default without `PRAGMA foreign_keys = ON;`. Deleting datasets can leave orphaned records. | Register SQLAlchemy event listener on `Engine` connect to execute `PRAGMA foreign_keys = ON;` on all SQLite connections. | Unit test verifying deleting a `Dataset` cascades to `LogRecord`, `MLExperiment`, `ClusterAssignment`, and `AnomalyResult`. |
| **ISSUE-03** | Frontend Dependencies | **HIGH** | `esbuild <= 0.24.2` (GHSA-67mh-4wv8-2f99) and `react-router-dom 6.22.0` have moderate/high vulnerabilities. | Upgrade `react-router-dom` to `>=6.28.2` and update `vite`/`esbuild` to secure patched releases. | Run `npm audit` and verify 0 vulnerabilities, then verify Vite production build succeeds. |
| **ISSUE-04** | Security / `LogCleaner` | **HIGH** | `LogRecord.raw_text` persists unredacted credentials (passwords, JWTs, API keys) into SQLite database and returns them via API. | Sanitize secrets at ingestion time in `LogRecord.raw_text` with masking e.g. `password=[REDACTED]`, while preserving structure for forensic analysis. | Ingestion test with sensitive auth logs verifying plaintext passwords do not exist in DB or API responses. |
| **ISSUE-05** | ML Evaluation / Benchmarks | **MEDIUM** | Anomaly detection evaluates only unsupervised scores; no ground-truth metrics (Precision, Recall, F1, ROC-AUC) on labeled validation benchmarks. | Build `backend/app/ml/evaluation/supervised_benchmarks.py` with synthetic labeled scenarios to evaluate detection quality without label leakage. | Automated test asserting Precision, Recall, F1, and ROC-AUC on injected benchmark datasets. |
| **ISSUE-06** | Performance / Approximate DBSCAN | **HIGH** | Pairwise distance queries in DBSCAN approximate mode scale poorly with brute-force cosine distance search. | Normalize feature vectors to unit length and use Euclidean spatial distance ($d_{cos} = \frac{1}{2} d_{euc}^2$) with tree-based nearest neighbors or parallel chunking. | Benchmark 50,000 logs verifying substantial runtime and memory reduction. |
| **ISSUE-07** | API Middleware & Observability | **MEDIUM** | API lacks `X-Request-ID` tracing, request correlation logging, and standardized RFC 7807 error envelopes. | Add `RequestIDMiddleware` and structured error handling middleware in `main.py`. | Integration test verifying `X-Request-ID` is returned on all responses and logged. |
| **ISSUE-08** | Multi-Format Ingestion | **MEDIUM** | Parsers lack comprehensive fixtures for Java stack traces, Python tracebacks, and Apache combined access logs. | Add dedicated fixtures and tests for Java, Python, Apache, Syslog, JSONL, and CSV logs in `backend/tests/fixtures/`. | Multi-format parser test suite covering all enterprise formats. |
| **ISSUE-09** | UI / Responsive Breakpoints | **MEDIUM** | Layout overflow and misaligned elements on tablet (768px) and mobile (390px) viewports; missing dark/light theme consistency. | Audit CSS and Tailwind classes across all 10 pages; enforce responsive grid layouts, scroll containers, and theme toggling. | Visual inspection and responsive component testing. |
| **ISSUE-10** | Local Deployment Automation | **MEDIUM** | Startup scripts do not check prerequisites or manage both backend API and dedicated worker process. | Create `start-logcluster.ps1` and `start-logcluster.sh` with Python/Node verification, Alembic migrations, worker launch, and web server launch. | Fresh environment startup test. |

---

## Action Plan Execution Sequence

1. **Phase 2: Security Hardening** (Resolve ISSUE-03, ISSUE-04)
2. **Phase 3: Production-Grade Background Worker Engine** (Resolve ISSUE-01)
3. **Phase 4: Database Reliability, API Standardization & Middleware** (Resolve ISSUE-02, ISSUE-07)
4. **Phase 5: Machine Learning Excellence & Evaluation Suite** (Resolve ISSUE-05, ISSUE-08)
5. **Phase 6: High-Performance Data Processing & 100k Benchmark** (Resolve ISSUE-06)
6. **Phase 7: Premium UI/UX Product Overhaul** (Resolve ISSUE-09)
7. **Phase 8: Comprehensive Automated Testing & Real-World Scenarios**
8. **Phase 9: Production-Like Local Deployment & Packaging** (Resolve ISSUE-10)
