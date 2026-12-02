# LogCluster — Known Limitations & Architectural Boundaries

In accordance with engineering integrity principles, this document provides an honest, empirical disclosure of current platform constraints and deployment boundaries.

---

## 1. Algorithmic & Machine Learning Limitations

### A. LOF on Highly Repetitive Enterprise Logs
- **Behavior**: Identical cleaned log messages produce identical L2-normalized TF-IDF feature vectors. Evaluating `LocalOutlierFactor` directly on thousands of identical copies creates degenerate zero-distance neighborhoods (`k-dist = 0`).
- **V6.1 Strategy**: `LOFDetector` evaluates cosine neighborhood density over distinct feature vector groups (`X_unique`) with clamped `effective_k = min(n_neighbors, n_unique - 1)` and combines structural isolation (`0.65`) with log-inverse template rarity (`0.35`), mapping scores back 1-to-1 to every `LogRecord`.
- **Remaining Limitation**: If a dataset has `<= 2` unique templates across all logs, cosine neighborhood geometry cannot discriminate local outliers and relies strictly on frequency rarity (or returns uniform `0.0` when all vectors are identical).

### B. Quadratic Scaling in DBSCAN and Hierarchical Clustering
- **Limitation**: Standard pairwise cosine/Euclidean distance computation scales as $O(N^2)$ memory/time.
- **Current Safeguard**: Automatic bounded sampling (`max_samples = 10,000` for DBSCAN with k-NN core approximation, `2,500` for Hierarchical) keeps resident RSS under 260 MB.

### C. Lexical Boundary in TF-IDF Vectorization
- **Limitation**: Word/character n-gram TF-IDF models lexical overlap rather than cross-synonym semantics without pretrained neural embeddings.

---

## 2. Deployment, Persistence & Concurrency Boundaries

### A. Render Free Tier Constraints
- **Cold Starts & Sleep**: Render Free web services spin down after inactivity; cold start + Alembic startup checks + initial synthetic dataset seeding take several seconds before `/api/v1/ready` reports `READY`.
- **Ephemeral Local Storage**: Without a paid persistent disk or external database, SQLite files (`logcluster.db`, `nexus_commerce.db`) and uploaded `.log` files live on the container filesystem and **do not persist across Render redeploys or container replacements**.
- **Memory & Upload Ceilings**: `render.yaml` caps `MAX_UPLOAD_SIZE_BYTES` at `5 MB` (`5242880`) and forces `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `NUMBA_NUM_THREADS=1` inside `--workers 1` to remain safely within Render Free's 512 MB RAM ceiling. Very large datasets (> 20k logs with dense PCA/t-SNE) are unsupported on Free tier hardware.

### B. SQLite Single-Writer Architecture
- **Behavior**: SQLite WAL mode supports concurrent reads alongside one writer. V6.1 eliminates intra-job self-deadlocks completely and uses short atomic commits plus bounded retries for cross-thread heartbeat/lease contention.
- **Limitation**: Running parallel independent heavy ingestion jobs simultaneously across multiple OS processes would still serialize on SQLite's single writer lock; a single continuous queue consumer (`hosted_worker` or `standalone_worker`) per SQLite file is recommended.

### C. Upstream Starlette Warning
- `starlette 0.38.6` (bundled with `fastapi 0.115.0`) emits `PendingDeprecationWarning: Please use import python_multipart instead` when `python-multipart >= 0.0.13` is installed. No functional impact occurs.

### D. Authentication & Free-Tier Operational Model
- **V6.2.0 Hardening**: Mutating analytics endpoints, job lifecycle controls, private uploaded datasets, external log ingestion (`/api/v1/ingest/logs` via `X-API-Key`), and NEXUS Commerce storefront carts/orders enforce PBKDF2-SHA256 + HS256 JWT authentication, server-side `RevokedToken` logout revocation, role-based access control (`ADMIN`, `ANALYST`, `VIEWER`), and owner-based dataset tenant isolation.
- **Controlled Academic Demo Mode**: When `LOGCLUSTER_DEMO_MODE=1` (enabled in Render Free & academic demo environments), users can obtain a temporary 1-click `ANALYST` or `VIEWER` sandbox token without exposing `ADMIN` privileges. Public sample datasets marked `is_public_demo=True` remain readable for evaluation.
- **UMAP Capability on Render Free**: `umap-learn` (`numba`/`llvmlite`) exceeds Render Free's 512 MB memory envelope and build ceiling. `capability_flags.umap_available` detects runtime availability dynamically; when absent, UMAP execution is rejected cleanly with HTTP `400` and disabled in the UI selector rather than failing mid-job.
- **Optional Local UMAP Execution**: On local workstations (>= 4 GB RAM), UMAP can be enabled by installing the optional package (`pip install umap-learn`) in your backend virtualenv and restarting the backend. Once detected, `capability_flags.umap_available` automatically flips to `true` and unlocks the UI dropdown.
