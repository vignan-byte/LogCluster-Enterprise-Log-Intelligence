# LogCluster V4.0 — Deployment & Installation Guide

## 1. System Requirements

- **Operating System:** Windows 10/11, macOS (12+), or Linux (Ubuntu 20.04+, RHEL 8+)
- **Python:** Python 3.10 or 3.11
- **Node.js:** Node.js 18.x or 20.x with npm 9+
- **Hardware:**
  - Minimum: 4 GB RAM, 2 CPU cores
  - Recommended: 8+ GB RAM, 4+ CPU cores (for 100k event benchmarking)

---

## 2. One-Command Local Startup

### Windows (PowerShell)
```powershell
# From the LogCluster root directory:
.\start-logcluster.ps1
```

The script automatically:
1. Verifies Python 3.10+ and Node.js 18+ prerequisites.
2. Applies Alembic database migrations (`python -m alembic upgrade head`).
3. Launches the dedicated background worker process (`python -m app.worker`).
4. Launches the FastAPI backend server (`uvicorn app.main:app --port 8000`).
5. Launches the React/Vite development server (`npm run dev`).

### Linux / macOS (Bash)
```bash
chmod +x start-logcluster.sh
./start-logcluster.sh
```

---

## 3. Docker & Containerized Orchestration

To run the complete platform using Docker Compose:

```bash
docker-compose up --build
```

### Services Orchestrated:
- `backend`: FastAPI API server on port 8000.
- `worker`: Dedicated background processing daemon sharing database volume.
- `frontend`: Nginx serving optimized React SPA on port 80.

---

## 4. Manual Step-by-Step Installation

### Step 4.1: Backend Setup
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Apply versioned database migrations
python -m alembic upgrade head

# Start backend server
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Step 4.2: Background Worker (Separate Terminal)
```bash
cd backend
python -m app.worker
```

### Step 4.3: Frontend Setup (Separate Terminal)
```bash
cd frontend
npm install
npm run dev
```

---

## 5. Service Endpoints & Health Probes

| Service / Interface | URL | Description |
| :--- | :--- | :--- |
| **Frontend Dashboard** | `http://localhost:5173` | React/TypeScript analytics interface |
| **API Documentation (Swagger)** | `http://127.0.0.1:8000/api/v1/docs` | Interactive OpenAPI documentation |
| **API ReDoc** | `http://127.0.0.1:8000/api/v1/redoc` | Alternative API reference |
| **Liveness Probe** | `http://127.0.0.1:8000/api/v1/health` | Returns service status and algorithms |
| **Readiness Probe** | `http://127.0.0.1:8000/api/v1/ready` | Verifies DB latency, storage writeability, worker status |

---

## 6. V6.2.0 Production Render Free Configuration & Database Upgrade

### Required / Recommended Environment Variables (`render.yaml` & `Dockerfile`)
- Runtime & Worker: `VERSION=6.2.0`, `LOGCLUSTER_HOSTED_WORKER=1`, `LOGCLUSTER_DEMO_MODE=1`, `MAX_UPLOAD_SIZE_BYTES=5242880`
- Single-Thread BLAS (512 MB guard): `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `NUMBA_NUM_THREADS=1`
- Production Security Secrets (configure in Render Dashboard Environment):
  - `LOGCLUSTER_SECRET_KEY` (or `LOGCLUSTER_JWT_SECRET`): 32+ byte random signing secret for HS256 JWT tokens
  - `LOGCLUSTER_ADMIN_EMAIL` / `LOGCLUSTER_ADMIN_PASSWORD`: initial ADMIN account credentials
  - `LOGCLUSTER_INGEST_API_KEYS`: pre-provisioned ingestion keys for `X-API-Key` header validation

### Populated Database Migration (`0005` -> `0006`) & Safe Rollback
```bash
cd backend
python -m alembic upgrade head                        # Upgrades safely to 0006_v62_security_and_isolation
python -m alembic downgrade 0005_v6_reliability_and_isolation   # Non-destructive rollback preserving datasets
```
Pre-existing V6.1.0 datasets retain `owner_id` / `is_public_demo` defaults during `0006` upgrade without table drops or record loss (verified by `test_v62_populated_v61_to_v62_migration_and_rollback`).
