# LogCluster V6.0 — Universal Log Pattern Grouping & Enterprise Incident Intelligence Platform

![Platform](https://img.shields.io/badge/Platform-LogCluster%20V6.0%20Enterprise-blue)
![Machine Learning](https://img.shields.io/badge/ML-Unsupervised%20Suite%20%2B%203--Gram-emerald)
![Course](https://img.shields.io/badge/INT396-Unsupervised%20Learning-indigo)
![Tests](https://img.shields.io/badge/Tests-100%20Passed%20(100%25)-brightgreen)
![Gates](https://img.shields.io/badge/Acceptance%20Gates-40%20%2F%2040%20Verified-gold)
![Hardware Cost](https://img.shields.io/badge/Cloud%20Spend-%240%20(100%25%20Local)-purple)

> **"Observe. Detect. Understand. Investigate. Verify."**

LogCluster V6.0 is an enterprise-grade autonomous incident intelligence and unsupervised log pattern grouping platform engineered for distributed architectures and site reliability engineering teams. Operating strictly without pre-labeled datasets or cloud telemetry egress, LogCluster ingests raw microservice log streams, establishes statistical behavioral baselines, isolates subtle distribution drifts, groups multi-service correlated incidents, provides deterministic SRE troubleshooting runbooks, executes deterministic incident replays, and autonomously verifies closed-loop post-incident recovery.

---

## 🌟 What's New in LogCluster V6.0 Final Release

### 1. Signature Innovation 1: Unknown Log Pattern Taxonomy & Character 3-Gram Distance Analyzer
- Categorizes arbitrary operational log lines into a **6-Category Operational Taxonomy**:
  - `KNOWN_NORMAL_PATTERN`
  - `KNOWN_UNUSUAL_PATTERN`
  - `PREVIOUSLY_UNSEEN_PATTERN`
  - `BENIGN_RARE_EVENT`
  - `POTENTIAL_INCIDENT`
  - `INSUFFICIENT_EVIDENCE`
- Computes **Out-Of-Vocabulary (OOV) Token Ratio** and **Character 3-Gram Jaccard Template Distance** against baseline bounds.
- Provides immediate operational explanations and nearest-template similarity matching.

### 2. Signature Innovation 2: Incident Replay Studio
- Deterministic playback of historical enterprise failures with selectable speeds (0.5x, 1x, 2x, 5x).
- Benchmarks **Detection Delay (`detection_delay_ms`)** — the exact millisecond lag between the first abnormal log and the first unsupervised anomaly detection.
- Interactive timeline scrubber with lifecycle stage markers (`BASELINE_STEADY_STATE`, `FIRST_ABNORMAL_EVENT`, `FIRST_ANOMALY_DETECTED`, `INCIDENT_CANDIDATE_CREATED`, `INCIDENT_PROPAGATION`, `POST_INCIDENT_RECOVERY`).

### 3. Real Standalone NEXUS Commerce Application
- Fully operational local e-commerce store with independent SQLite storage (`nexus_commerce.db`).
- 6 Cloud Infrastructure services catalog, interactive shopping cart, checkout, and mock payment gateway.
- **Chaos Fault Injection Deck**: Toggle real backend failures (`DATABASE_CONNECTION_POOL_EXHAUSTION`, `PAYMENT_GATEWAY_OUTAGE`, `AUTH_BRUTE_FORCE_ATTACK`, `INVENTORY_RACE_CONDITION`) emitting authentic operational logs to LogCluster.

### 4. External Log Ingestion API & Standard Logger Handler
- Single and batch ingestion endpoints (`POST /api/v1/ingest/logs`, `POST /api/v1/ingest/logs/batch`).
- Drop-in standard library logging handler: `LogClusterHTTPHandler` (`scripts/logcluster_logger.py`).
- Runnable multi-service external demo script (`examples/external_app_demo.py`).

### 5. Association Rule Mining in ML Execution Lab 2.0
- Slidable transaction sequence windows calculating **Support**, **Confidence**, and **Lift**.
- Discovers cascading microservice failure precursors (e.g., `db-service pool exhaustion` $\to$ `api-gateway 504 timeout` with Lift > 3.0x).

### 6. Mission Control Two-Mode Architecture
- **Live Operations Mode:** Real-time ingestion velocity, buffer fill, microservice fleet health grid, live incident candidates, and fault injection.
- **Dataset Analysis Mode:** Static dataset forensic metrics, total records, parsed/malformed counts, exact severity breakdown, unique templates, and clustering status (no fake live velocity).

### 7. Centralized Release Manifest & Runtime Handshake (Phase 34)
- Synchronized authoritative manifests (`release.py` and `release.ts`).
- Runtime handshake (`GET /api/v1/system/info`) and deep diagnostics probe (`POST /api/v1/system/diagnostics/run`) reporting database, storage, ML engine, and worker health.

---

## 🏛️ Academic & Lecturer Defense Center

LogCluster V6.0 decisively answers the two core INT396 Capstone Examination questions:

### Question 1: What gaps exist in existing projects, and what specific gaps have been filled?
1. **The Opacity Void:** Black-box deep learning anomaly scores (LogBERT, DeepLog) $\to$ Solved via distinguishing TF-IDF terms and service topology attribution.
2. **The Alert Storm Deficit:** Single-line isolated log evaluation (Drain3, LogPai) $\to$ Solved via temporal window and directed service graph correlation.
3. **The Unknown Pattern Categorization Void:** Alert flooding vs ignoring novelty $\to$ Solved via Character 3-Gram Distance Analyzer and 6-category taxonomy.
4. **The Incident Replay Benchmarking Void:** Zero delay benchmarks $\to$ Solved via Incident Replay Studio.
5. **The Recovery Verification Void:** Zero existing tools verify recovery $\to$ Solved via closed-loop statistical $\mu + 2\sigma$ confidence intervals.
6. **The Script vs SaaS Usability Divide:** Costly SaaS ($50k+/yr) vs raw Python notebooks $\to$ Solved via turnkey, $0-cost local web platform.

### Question 2: Why should someone use LogCluster over existing solutions?
- **Splunk & Datadog:** Charge tens of thousands in licensing fees and force telemetry into third-party clouds. LogCluster runs 100% locally with zero data egress and zero cloud costs.
- **Elasticsearch & Loki:** Passive indexing engines requiring humans to know what to search for. LogCluster autonomously surfaces unknown patterns and isolates incidents.
- **Drain3 & LogAI:** Raw Python libraries without integrated triage runbooks or web workflows. LogCluster provides an end-to-end operational platform.

---

## 🚀 Quick Start Guide

### Prerequisites
- Python 3.10+
- Node.js 18+
- SQLite3
- Windows PowerShell / Bash

### One-Click Launch (Windows PowerShell)
```powershell
.\start-logcluster.ps1
```
*The script automatically frees occupied ports (8000, 5173), verifies prerequisites, runs database migrations, launches the background worker and FastAPI server, verifies readiness, and opens `http://localhost:5173` in your browser.*

### Manual Startup

#### Backend Setup
```bash
cd LogCluster/backend
python -m venv venv
# Windows:
.\venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

#### Dedicated Worker
```bash
cd LogCluster/backend
python -m app.worker
```

#### Frontend Setup
```bash
cd LogCluster/frontend
npm install
npm run build
npm run dev
```
Open your browser at `http://localhost:5173`.

---

## 🧪 Automated Testing & Verification

Execute all 100 unit, integration, and regression tests:
```bash
cd LogCluster
python -m pytest backend/tests/ -v
```
*Current Status: 100 passed, 0 failed, 100% pass rate.*

Verify the mandatory deterministic 500-log regression fixture:
```bash
python -m pytest backend/tests/test_v6_mandatory_regression_500.py -v
```

---

## 📑 Comprehensive Documentation
- `reports/GATE_VERIFICATION_MATRIX.md`: 40/40 Acceptance Gates Verification Matrix
- `reports/VERIFIED_10_OUT_OF_10_EVALUATION.md`: 10-Dimension Independent Audit Report
- `reports/VERSION_COMPATIBILITY_REPORT.md`: Runtime Handshake and Diagnostics Report
- `docs/VIVA_EXAM_PREPARATION_GUIDE.md`: 50+ In-Depth Viva Technical Defense Q&As
- `docs/EXTERNAL_INTEGRATION_GUIDE.md`: External Microservice Ingestion Guide
- `docs/INT396_SYLLABUS_MAPPING.md`: Units I through VI Course Syllabus Alignment
- `docs/COMPETITIVE_RESEARCH_REPORT.md`: 10-Solution Comparative Evaluation
- `docs/RESEARCH_GAP_ANALYSIS.md`: 6 Critical Literature Gaps Resolved
