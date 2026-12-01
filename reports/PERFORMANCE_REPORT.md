# LogCluster V6.1.0 — Performance & Hosted-Mode Benchmark Report

## 1. Local Hosted-Mode Benchmark Environment (`LOGCLUSTER_HOSTED_WORKER=1`)
- **Execution Mode:** Single Uvicorn `--workers 1` HTTP server + Hosted Background Queue Consumer thread (`hosted-job-worker`) + WAL SQLite database
- **Thread Bounds:** `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `NUMBA_NUM_THREADS=1`
- **Hardware:** Windows workstation (12 logical CPU cores, Python 3.10.11)
- **Measurement Date:** 2026-12-01

> **Environment Distinction Notice:** Numbers below were measured locally in hosted-worker container configuration (`--workers 1`, `OMP_NUM_THREADS=1`). Actual Render Free wall-clock timings on shared 0.1–0.5 vCPU containers will be higher and vary with container load.

---

## 2. Hosted-Mode Background K-Means Benchmarks (`k=5`, `word_tfidf`, `max_features=1000`)

| Log Volume | Job Completion | SQLite Lock Errors | Queue Wait (s) | ML Compute (ms) | Persistence & Overhead (ms) | Total Wall Time (s) | API `/health` Latency During Job (ms) | Process RSS (MB) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **500 logs** | COMPLETED | **0** | 1.013 | 25.52 | 140.62 | 1.179 | 2.36 | **220.95** |
| **1,000 logs** | COMPLETED | **0** | 0.819 | 94.57 | 469.36 | 1.383 | 1.69 | **224.19** |
| **5,000 logs** | COMPLETED | **0** | 0.402 | 120.99 | 1,872.07 | 2.395 | 1.69 | **235.89** |
| **10,000 logs** | COMPLETED | **0** | 0.784 | 310.84 | 3,561.81 | 4.657 | 3.12 | **255.29** |

### Key Observations
1. **100% Background Job Completion Rate:** 12/12 hosted E2E jobs + 4/4 benchmark jobs completed (`FAILED = 0`, `database is locked = 0`).
2. **Non-Blocking API Responsiveness:** Even while persisting 10,000 cluster assignments in SQLite, `/api/v1/health` responded in **3.12 ms**.
3. **Render Free Memory Fit:** Peak resident memory (RSS) at 10,000 logs with `OMP_NUM_THREADS=1` measured **255.29 MB**, remaining safely inside a 512 MB container ceiling.
4. **Short Write Transactions:** ML computation (`25.52 ms` to `310.84 ms`) runs lock-free before opening an atomic persistence transaction.

---

## 3. Live Hosted E2E Workflow Verification (`http://127.0.0.1:8001`)
- **Synthetic E-Commerce Microservices (900 logs):**
  - `K-Means (k=5, background=true)`: Completed in `1.335 s` (`queue_wait = 0.665 s`, `silhouette = 0.8083`, `5` descriptive clusters).
  - `Isolation Forest (contamination=0.05, background=true)`: Completed (`34` flagged anomalies).
  - `Local Outlier Factor (k=20, contamination=0.05, background=true)`: Completed (`240` flagged anomalies, `0` duplicate-vector warnings).
  - `TruncatedSVD & Centered PCA (background=true)`: Both completed (`900` projected points persisted).
  - `Repeated Clustering & Multi-Dataset Queueing`: Completed (`6` versioned experiments preserved without overwriting history).
