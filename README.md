# LogCluster V6.1.0 — Production Reliability Release

**Universal Log Pattern Grouping & Enterprise Incident Intelligence Platform**  
*INT396 — Unsupervised Learning Academic & Portfolio Project*

> **Tagline:** Observe. Detect. Understand. Investigate. Verify.

---

## Overview

LogCluster combines unsupervised log template extraction, clustering (K-Means, MiniBatch K-Means, K-Medoids, Hierarchical, DBSCAN), anomaly detection (Isolation Forest, Local Outlier Factor), dimensionality reduction (PCA, TruncatedSVD), incident correlation, and the **NEXUS Commerce** local enterprise telemetry simulator inside a unified React/TypeScript + FastAPI + SQLite platform.

**V6.1.0** resolves the background job execution, SQLite locking, schema drift, and hosted-worker lifecycle failures observed in single-instance Render Free Docker deployments (`LOGCLUSTER_HOSTED_WORKER=1`).

---

## Key V6.1.0 Production Reliability Improvements

- **Single-Writer SQLite Transaction Discipline (`backend/app/services/ml_service.py`, `backend/app/db/retry.py`, `backend/app/db/session.py`):**
  - Enabled SQLite WAL mode, `foreign_keys=ON`, `synchronous=NORMAL`, and `PRAGMA busy_timeout=15000`.
  - Separated read queries, lock-free ML compute, cancellation/lease checks, and atomic single-transaction DB writes with zero `progress_callback` DB updates inside active write transactions (eliminating the `92%` `sqlite3.OperationalError: database is locked` self-deadlock).
  - Added bounded retry helper `run_with_sqlite_retry` for genuine transient lock contention on lease renewals, heartbeats, and progress updates.
- **Durable Queue & Hosted Worker Lifecycle (`backend/app/worker.py`, `backend/app/services/job_service.py`, `backend/app/main.py`):**
  - Standardized all background ML, dataset ingestion, and report endpoints on `JobService.submit_task(...)` (`execution_mode="DURABLE_QUEUE"`).
  - Enforced active `(dataset_id, job_type)` uniqueness via partial unique index `uq_active_job_dataset_type` in Alembic migration `0005_v6_reliability_and_isolation` and handled `IntegrityError` cleanly as `JobConflictError`.
  - Added cooperative shutdown (`register_signals=False` in hosted Uvicorn mode, `request_stop()` + bounded thread join), bounded JSON truncation via `build_bounded_result_summary`, `POST /api/v1/jobs/{job_id}/retry`, sanitized public error messages, and selective `recover_interrupted_jobs(preserve_queued=True)`.
- **Truthful Health & Schema Readiness (`backend/app/api/v1/endpoints/system.py`, `health.py`, `backend/app/core/release.py`):**
  - Dynamically checks `alembic_version` against head `0005_v6_reliability_and_isolation`, reports `DEGRADED` / HTTP `503` on `/ready` when the hosted worker is offline or schema is behind, and surfaces live queue age/depth metrics.
- **ML Edge Cases & UI Polling (`backend/app/ml/anomaly/local_outlier_factor.py`, `frontend/src/utils/jobPoller.ts`):**
  - Groups identical feature vectors before evaluating LOF (eliminating duplicate-vector warnings and combining structural NOF with log-inverse pattern rarity), plus empty/low-rank guards across clusterers and reducers.
  - Added resilient frontend job polling and `BackgroundJobBanner` feedback across Cluster Intelligence, Anomaly Detection, and Visualization Studio.

---

## Local Development Startup

### Windows (Recommended)

From the `LogCluster` repository root:

```powershell
.\start-logcluster.ps1
```

Or run backend and frontend separately:

```powershell
# Backend (from LogCluster\backend)
uvicorn app.main:app --reload --port 8000

# Frontend (from LogCluster\frontend)
npm install
npm run dev
```

### Linux / macOS

```bash
./start-logcluster.sh
```

---

## Hosted Docker / Render Free Deployment

The production Docker configuration runs a single Uvicorn process (`--workers 1`) with an in-process background worker enabled via environment variable:

- `LOGCLUSTER_HOSTED_WORKER=1`
- `OMP_NUM_THREADS=1`
- `VERSION=6.1.0`

**Render Free Operational Caveat:** Render Free instances use ephemeral local storage (SQLite databases and uploaded files reset on container rebuild/redeploy unless backed by a persistent disk) and sleep after periods of HTTP inactivity. See [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) for full details.

---

## Database Migrations & Rollback (Alembic)

From `LogCluster/backend`:

```bash
# Check current revision
alembic current

# Upgrade to V6.1.0 head (0005_v6_reliability_and_isolation)
alembic upgrade head

# Rollback one revision if needed
alembic downgrade 0004
```

Back up your SQLite database file before running upgrades or downgrades in persistent environments.

---

## Verification & Documentation

- **Automated Test Suite:** `python -m pytest backend/tests/ -v` (`120` tests covering V6.0 functional regression, NEXUS Commerce telemetry, and V6.1.0 reliability/isolation).
- **Frontend Production Build:** `npm run build` (from `frontend/`).
- **Root Cause & Changelog:** [docs/V6.1_ROOT_CAUSE_AND_CHANGELOG.md](docs/V6.1_ROOT_CAUSE_AND_CHANGELOG.md)
- **Known Limitations:** [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md)
- **Performance Report:** [reports/PERFORMANCE_REPORT.md](reports/PERFORMANCE_REPORT.md)
- **Version Compatibility:** [reports/VERSION_COMPATIBILITY_REPORT.md](reports/VERSION_COMPATIBILITY_REPORT.md)
- **Verification Assessment:** [reports/VERIFIED_10_OUT_OF_10_EVALUATION.md](reports/VERIFIED_10_OUT_OF_10_EVALUATION.md)
