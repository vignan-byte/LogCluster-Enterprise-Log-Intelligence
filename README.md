# LogCluster V6.2.0 — Complete Functional & Enterprise Hardening Release

**Universal Log Pattern Grouping & Enterprise Incident Intelligence Platform**  
*INT396 — Unsupervised Learning Academic & Portfolio Project*

> **Tagline:** Observe. Detect. Understand. Investigate. Verify.

---

## Overview

LogCluster combines unsupervised log template extraction, clustering (K-Means, MiniBatch K-Means, K-Medoids, Hierarchical, DBSCAN), anomaly detection (Isolation Forest, Local Outlier Factor), dimensionality reduction (PCA, TruncatedSVD, t-SNE), incident correlation, and the **NEXUS Commerce** local enterprise telemetry simulator inside a unified React/TypeScript + FastAPI + SQLite platform.

**V6.2.0** completes full end-to-end functional reliability, security hardening, multi-tenant dataset isolation, live commerce stability, log parsing accuracy, responsive UI engineering across desktop/tablet/mobile, and complete browser/pytest verification.

---

## Key V6.2.0 Improvements

- **Complete Authentication, RBAC & Dataset Tenant Isolation (`backend/app/core/security.py`, `backend/app/api/v1/endpoints/auth.py`, Alembic `0006_v62_security_and_isolation`):**
  - Enforces PBKDF2-SHA256 (`200,000` iterations) password hashing and HS256 JWT tokens with expiration (`exp`), token IDs (`jti`), and server-side revocation (`RevokedToken` table on logout).
  - Enforces role-based permissions (`ADMIN`, `ANALYST`, `VIEWER`) and owner-based read/write/delete dataset isolation (`401` unauthenticated/expired/revoked, `403` viewer mutations or cross-user access), while preserving controlled non-admin sandbox access (`LOGCLUSTER_DEMO_MODE=1`) for academic demos.
  - Requires `X-API-Key` (validated against env `LOGCLUSTER_INGEST_API_KEYS` or hashed DB `IngestApiKey` records) or authenticated Bearer session for external ingestion (`/api/v1/ingest/logs`).
- **HTTP Security, Rate Limiting & Export Hardening (`backend/app/middleware/security.py`, `rate_limit.py`, `reports.py`):**
  - Attaches strict security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `Content-Security-Policy`, `HSTS`) across both API responses and frontend HTML responses.
  - Applies sliding-window rate limiting (`429 Too Many Requests` + `Retry-After`) across login/register, file upload, ingestion, and ML compute routes.
  - Sanitizes `Content-Disposition` filenames against CRLF/quote/semicolon injection on report and log downloads.
- **NEXUS Commerce Storefront Stability (`frontend/src/pages/NexusCommercePage.tsx`, `backend/app/commerce/`, `backend/app/api/v1/endpoints/nexus_commerce.py`):**
  - Eliminated the `/commerce` React crash via defensive fault schema normalization (`fault_type` / `id`), added route-level `ErrorBoundary` recovery wrappers, and implemented full shopper register/login/logout, product search/category filters, inventory management, cart item quantity controls (`+/-`), payment checkout simulation, order receipts, and fault injection.
- **Accurate Multi-Format Ingestion, SQLite Regex Search & Dataset Isolation (`dataset_service.py`, `log_service.py`, `baselines.py`, `incidents.py`):**
  - Supports whole-file JSON arrays and wrapper payloads (`logs`/`records`/`events`), malformed JSON accounting, CSV header extraction/skipping, `0`-byte & whitespace upload rejection (`HTTP 400`), escaped `LIKE` `%`/`_` wildcards, bounded Python SQLite `REGEXP` evaluation (with HTTP `400` on invalid regex), time-range slicing (`start_time`/`end_time`), and filtered CSV/JSON log exports.
  - Strictly isolates behavior baselines (`BehaviorBaseline.dataset_id`) and incident correlation (`dataset_id` bypasses global live buffers cleanly) with conservative confidence calibration (`0.0` for `INSUFFICIENT_EVIDENCE`).
- **Truthful Runtime Capabilities, Responsive UI & Global Navigation (`Navbar.tsx`, `SettingsPage.tsx`, `VisualizationStudioPage.tsx`):**
  - Detects optional `umap-learn` availability dynamically (`capability_flags.umap_available`); rejects unsupported UMAP execution cleanly with HTTP `400` and disables it in the selector instead of spawning guaranteed-fail jobs.
  - Adds Global Search (`Ctrl+K`), live Notifications popover, route breadcrumbs, API Docs link, persistent Light/Dark theming, API Key manager, visualization SVG/PNG exports, dynamic NEXUS EPS adjustment (`POST /api/v1/live/nexus/rate`), accessible `Jobs Center` (`role="dialog"`, `Escape`), and responsive layouts across `1920x1080`, `1366x768`, `768x1024`, and `390x844` with zero horizontal overflow.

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

The production Docker configuration runs a single Uvicorn process (`--workers 1`) with an in-process background worker enabled:

- `LOGCLUSTER_HOSTED_WORKER=1`
- `LOGCLUSTER_DEMO_MODE=1`
- `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `NUMBA_NUM_THREADS=1`
- `VERSION=6.2.0`

**Render Free Operational Caveat:** Render Free instances use ephemeral local storage (SQLite databases and uploaded files reset on container rebuild/redeploy unless backed by a persistent disk) and sleep after periods of HTTP inactivity. Configure `LOGCLUSTER_JWT_SECRET`, `LOGCLUSTER_INGEST_API_KEYS`, and `LOGCLUSTER_ADMIN_EMAIL`/`LOGCLUSTER_ADMIN_PASSWORD` in Render Environment settings when deploying publicly. See [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) for details.

---

## Database Migrations & Rollback (Alembic)

From `LogCluster/backend`:

```bash
# Check current revision
alembic current

# Upgrade to V6.2.0 head (0006_v62_security_and_isolation)
alembic upgrade head

# Rollback to V6.1.0 revision if needed
alembic downgrade 0005_v6_reliability_and_isolation
```

Back up your SQLite database file before running upgrades or downgrades in persistent environments.

---

## Verification & Documentation

- **Automated Test Suite:** `python -m pytest backend/tests/ -v` (`128` passed across core ML, V6.0 functional workflows, NEXUS Commerce, V6.1 reliability/isolation, and V6.2 enterprise security/hardening).
- **Frontend Production Build:** `npm run build` (`tsc && vite build` in `frontend/`).
- **Changelog:** [docs/V6.2_CHANGELOG.md](docs/V6.2_CHANGELOG.md)
- **Issue Traceability:** [docs/V6.2_ISSUE_TRACEABILITY_MATRIX.md](docs/V6.2_ISSUE_TRACEABILITY_MATRIX.md)
- **Verified Metrics:** [reports/V6.2_VERIFIED_METRICS.md](reports/V6.2_VERIFIED_METRICS.md)
