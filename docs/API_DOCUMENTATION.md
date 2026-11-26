# LogCluster V2.0 — REST API Documentation

All API routes are prefixed under `/api/v1`. Interactive Swagger documentation and OpenAPI specifications are available at `/api/v1/docs` and `/api/v1/openapi.json`.

---

## 1. Datasets API (`/api/v1/datasets`)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | List all uploaded and seeded datasets with parse status and line counts. |
| `POST` | `/upload` | Multipart file upload for raw log files (`.log`, `.json`, `.csv`, `.txt`). |
| `GET` | `/{dataset_id}` | Retrieve dataset metadata by ID. |
| `GET` | `/{dataset_id}/stats` | Quantitative log metrics: level breakdown, service breakdown, cluster/anomaly count. |
| `POST` | `/seed-samples` | Seed high-volume synthetic datasets (Auth logs, E-Commerce logs, Nginx access logs). |
| `DELETE` | `/{dataset_id}` | Cascade delete dataset and all associated records, assignments, and experiments. |

---

## 2. Logs Explorer API (`/api/v1/logs`)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/{dataset_id}` | Paginated query of log records with faceted filters: `query`, `use_regex`, `level`, `service`, `source`, `cluster_id`, `is_anomaly`, `sort_by`, `sort_desc`, `page`, `page_size`. |
| `GET` | `/{dataset_id}/detail/{log_id}` | Full detail inspection for a single log record including template, parsed tokens, and vector coordinates. |

---

## 3. Clustering API (`/api/v1/clustering`)

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/{dataset_id}/run` | Execute unsupervised clustering algorithm. Supports `kmeans`, `minibatch_kmeans`, `kmedoids`, `dbscan`, `hierarchical`. Generates versioned `MLExperiment` and `ClusterAssignment` rows. |
| `GET` | `/{dataset_id}/latest` | Fetch the active/latest clustering partition, cluster profiles, and internal evaluation metrics. |
| `GET` | `/{dataset_id}/elbow` | Compute K-Means inertia and silhouette scores across $k=2\dots 8$ for optimal cluster count discovery. |
| `GET` | `/{dataset_id}/k-distance` | Calculate sorted $k$-nearest neighbor distance curve to guide DBSCAN $\epsilon$ selection. |

### Clustering Request Schema
```json
{
  "algorithm": "kmeans",
  "feature_type": "word_tfidf",
  "n_clusters": 5,
  "eps": 0.35,
  "min_samples": 3,
  "approximate": false,
  "linkage": "average",
  "batch_size": 1024,
  "sample_limit": 10000,
  "max_features": 1000,
  "random_state": 42
}
```

---

## 4. Anomaly Detection API (`/api/v1/anomalies`)

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/{dataset_id}/run` | Train unsupervised anomaly detector (`isolation_forest` or `lof`) and compute normalized outlier score $[0, 1]$. Generates versioned `AnomalyResult` rows. |
| `GET` | `/{dataset_id}/top` | Retrieve top ranked anomalous events ordered by descending suspiciousness score. |

---

## 5. Visualizations API (`/api/v1/visualizations`)

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/{dataset_id}/run` | Compute 2D coordinate projection via `svd` (TruncatedSVD), `pca` (Centered PCA), `tsne`, or `umap`. Generates versioned `ProjectionResult` rows. |
| `GET` | `/{dataset_id}` | Retrieve 2D projected scatter points for interactive canvas rendering. |

---

## 6. Model Experiments & Versioning API (`/api/v1/experiments`)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/{dataset_id}/matrix` | Live comparative evaluation matrix across all executed historical runs. |
| `GET` | `/{dataset_id}/list` | List all historical `MLExperiment` records for the dataset. |
| `GET` | `/{dataset_id}/active` | Retrieve currently active experiments across task types. |
| `POST` | `/{dataset_id}/activate/{experiment_id}` | Switch active partition back to any previous historical run without re-running models. |

---

## 7. Pattern & Incident Intelligence API (`/api/v1/investigations`)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/patterns/{dataset_id}` | Template frequency distribution: frequent operational baselines ($>3$) vs rare zero-day patterns ($\le 3$). |
| `GET` | `/incidents/{dataset_id}` | Automated incident candidate detection grouping repeated anomaly bursts by service and pattern. |
| `GET` | `/notes/{dataset_id}` | Retrieve analyst investigation notes. |
| `POST` | `/notes/{dataset_id}` | Create an investigation note referencing a log record, cluster, or anomaly. |
| `PATCH` | `/notes/{note_id}/status` | Update note review status (`UNREVIEWED`, `INVESTIGATING`, `CONFIRMED_ANOMALY`, `BENIGN_FALSE_POSITIVE`, `RESOLVED`). |
| `DELETE` | `/notes/{note_id}` | Delete an investigation note. |

---

## 8. Background Jobs API (`/api/v1/jobs`)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/{job_id}` | Poll execution status, progress percentage, and results for asynchronous background jobs. |
| `GET` | `/` | List recent background processing jobs. |

---

## 9. Reports & Health API (`/api/v1/reports`, `/api/v1/health`)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/reports/{dataset_id}/json` | Structured JSON dump of dataset health, active clusters, anomalies, and metrics. |
| `GET` | `/reports/{dataset_id}/csv` | Labeled CSV export containing original raw logs with assigned cluster IDs and anomaly scores. |
| `GET` | `/reports/{dataset_id}/pdf` | Executive summary PDF report generated via ReportLab. |
| `GET` | `/health` | Liveness and readiness probe reporting FastAPI status and timestamp. |
