# LogCluster V2.0 — System Architecture & Design

## Architectural Diagram

```mermaid
flowchart TD
    subgraph Client ["Frontend Client (React 18 + TypeScript + Vite)"]
        UI[Observability UI]
        LE[Log Explorer]
        CI[Cluster Intelligence & Feature Lab]
        AC[Anomaly Detection Center]
        PI[Pattern & Incident Intelligence]
        MC[Model Comparison & Version Lab]
        VS[Visualization Studio]
        DM[Dataset Management]
        RE[Reports & Exports]
    end

    subgraph API ["REST API Layer (FastAPI)"]
        EP_HEALTH["/api/v1/health"]
        EP_DATA["/api/v1/datasets"]
        EP_LOGS["/api/v1/logs"]
        EP_CLUST["/api/v1/clustering"]
        EP_ANOM["/api/v1/anomalies"]
        EP_VIZ["/api/v1/visualizations"]
        EP_EXP["/api/v1/experiments"]
        EP_INV["/api/v1/investigations"]
        EP_JOB["/api/v1/jobs"]
        EP_REP["/api/v1/reports"]
    end

    subgraph ServiceLayer ["Service Orchestration & Worker Layer"]
        DS[Dataset Service]
        LS[Log Service]
        MLS[ML Orchestration Service]
        INV[Investigation Service]
        JOB[Job Service / ThreadPool Worker]
        RPS[Report Generator]
        
        subgraph Pipeline ["Unsupervised ML Pipeline"]
            CLEAN[Entity Cleaner & Template Extractor]
            PARSE[Multi-Format Streaming Parsers]
            TFIDF[Multi-Modal Feature Lab: Word / Char n-grams / Template]
            KM[K-Means Clusterer]
            MBKM[MiniBatch K-Means]
            KMED[K-Medoids PAM Exemplars]
            DB[DBSCAN Exact / Approximate Core-KNN]
            HC[Hierarchical Agglomerative & SciPy Dendrogram]
            IF[Isolation Forest]
            LOF[Local Outlier Factor]
            SVD[TruncatedSVD 2D]
            PCA[Centered PCA Sample]
            TSNE[t-SNE Cosine Manifold]
            UMAP[UMAP Projection]
            EVAL[Internal Metrics: Silhouette, Davies-Bouldin, Calinski-Harabasz, ARI]
        end
    end

    subgraph Persistence ["Persistence Layer (SQLite + Alembic Migration)"]
        DB_EXP[(ml_experiments: versioned runs)]
        DB_ASSIGN[(cluster_assignments: per-record per-run)]
        DB_ANOM[(anomaly_results: scores & attribution)]
        DB_PROJ[(projection_results: 2D coordinates)]
        DB_NOTE[(investigation_notes: analyst triage)]
        DB_INC[(incident_candidates: correlated bursts)]
        DB_JOBS[(processing_jobs: async worker status)]
        DB_LOGS[(log_records: active view cache)]
        FS[Disk Storage: raw / samples / reports]
    end

    Client --> API
    API --> ServiceLayer
    ServiceLayer --> Pipeline
    ServiceLayer --> Persistence
```

## Layered Architecture Details

### 1. Presentation Layer (Frontend)
- **Framework**: React 18, TypeScript, Vite.
- **Styling**: Tailwind CSS with enterprise obsidian dark mode and daylight light mode.
- **Visualizations**: Interactive SVG coordinate canvas (ScatterPlot2D with zoom/pan and anomaly haloing) and Recharts (elbow curves, k-distance graphs, cluster size distributions).
- **Navigation & Routing**: React Router v6 with 10 dedicated SaaS workspaces:
  1. `OverviewPage`: Executive KPIs, dataset health, cluster distribution.
  2. `LogExplorerPage`: Live faceted log search, regex filtering, cluster filtering, detail modal.
  3. `ClusterIntelligencePage`: Algorithm execution (K-Means, MiniBatch, K-Medoids, DBSCAN, Hierarchical), Feature Lab, Elbow diagnostic, k-distance plot, dendrogram preview.
  4. `AnomalyDetectionPage`: Isolation Forest, LOF, suspiciousness gauge, contextual attribution, quick triage note creation.
  5. `PatternIntelligencePage`: Structural template frequency, rare/singleton isolation, automated incident candidates, triage notes feed.
  6. `ModelComparisonPage`: Live comparison matrix across all models, non-destructive historical experiment activation.
  7. `VisualizationStudioPage`: 2D projections (SVD, PCA, t-SNE, UMAP) with explained variance metrics.
  8. `DatasetManagementPage`: Multi-format log upload, sample generator, file management.
  9. `ReportsPage`: Export to structured JSON, labeled CSV, and formatted PDF.
  10. `SettingsPage`: Model thresholds, memory limits, processing defaults.

### 2. Application Layer (Backend FastAPI)
- **Routes & Controllers**: Cleanly modularized endpoints in `app/api/v1/endpoints/`.
- **Validation**: Strict Pydantic v2 schemas for all requests and responses.
- **Error Handling**: Graceful error interception, structured HTTP exceptions, no leaked stack traces.

### 3. Machine Learning & Investigation Layer
- **Multi-Modal Text Features**: `LogFeatureExtractor` supporting Word TF-IDF, Character n-grams ($n \in [3, 5]$), and Structural Template TF-IDF with in-memory artifact caching.
- **Partitioning Suite**:
  - `KMeansClusterer`: init='k-means++', inertia tracking, elbow diagnostics, cross-seed ARI stability.
  - `KMedoidsClusterer`: Partitioning Around Medoids (PAM) with cosine distance, selecting actual exemplar log messages.
  - `DBSCANClusterer`: Metric='cosine', noise isolation, exact and approximate nearest-core modes without conflating unsampled records.
  - `HierarchicalClusterer`: Metric='cosine' (Average, Complete, Single) and Metric='euclidean' (Ward); generates interactive SciPy dendrogram tree nodes.
- **Anomaly Detection**:
  - `IsolationForestDetector`: Path length scoring normalized into $[0, 1]$ index.
  - `LOFDetector`: Local density divergence modeling with cosine distance.
  - `LogContextAnalyzer`: Contextual categorization (template rarity, critical severity, content novelty).
- **Pattern & Incident Intelligence**:
  - `InvestigationService`: Template frequency analysis (frequent baseline $>3$ vs. rare $\le 3$), incident candidate grouping by service and attack signatures.

### 4. Versioned Persistence Layer
- **Alembic Database Migrations**: Complete relational schema versioning.
- **Non-Destructive Experiment Storage**: Each clustering, anomaly, or visualization run creates an isolated `MLExperiment` and child records (`ClusterAssignment`, `AnomalyResult`, `ProjectionResult`).
- **Seamless Experiment Activation**: Users can switch active experiment partitions at any time via `POST /experiments/{dataset_id}/activate/{experiment_id}`, updating the cached active view on `LogRecord` without re-running models.
