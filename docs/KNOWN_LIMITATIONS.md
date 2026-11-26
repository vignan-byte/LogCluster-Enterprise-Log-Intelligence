# LogCluster — Known Limitations & Future Enhancements

In accordance with engineering integrity principles, this document provides an honest, empirical disclosure of current platform constraints and architectural boundaries.

---

## 1. Algorithmic & Computational Limitations

### A. Quadratic Scaling in DBSCAN and Hierarchical Clustering
- **Limitation**: Both DBSCAN and Agglomerative Hierarchical clustering have $O(N^2)$ time and space complexity with respect to pairwise distance calculations.
- **Empirical Boundary**: On datasets exceeding 10,000 events, full distance matrix computation can exhaust workstation RAM.
- **Current Safeguard**: The platform automatically subsamples representative subsets (10,000 for DBSCAN, 2,500 for Hierarchical) and documents this in response metadata.
- **Future Upgrade**: Approximate nearest-neighbor graph construction (e.g. HNSW, Annoy) to scale DBSCAN to $O(N \log N)$.

### B. Vocabulary Overlap in TF-IDF Representations
- **Limitation**: TF-IDF models word and character n-gram frequencies. If two log messages describe the identical root cause using completely distinct vocabulary (e.g. *"out of storage space"* vs *"disk capacity exhausted"*), TF-IDF assigns them orthogonal vectors ($\cos \theta = 0$).
- **Future Upgrade**: Optional fine-tuned sentence transformer embeddings (e.g. `all-MiniLM-L6-v2`) via an asynchronous GPU/CPU worker.

---

## 2. Infrastructure & Persistence Boundaries

### A. SQLite Concurrency
- **Limitation**: SQLite operates with file-level write locking. While read throughput is high, multiple simultaneous file uploads or parallel ML training jobs will experience write contention.
- **Future Upgrade**: Migration to PostgreSQL or TimescaleDB using the existing SQLAlchemy 2.0 ORM abstraction.

### B. Ingestion Execution Model
- **Limitation**: Ingestion of uploaded files executes synchronously within the request context. While a 10,000-line file parses in ~3.3 seconds, files exceeding 500,000 lines would block the HTTP worker.
- **Future Upgrade**: Decoupled asynchronous background task queue (Celery or RQ with Redis).

### C. Single-User Authentication Boundary
- **Limitation**: The platform is configured for single-node local development and laboratory environments. It does not enforce multi-tenancy, JWT session tokens, or RBAC user roles.
