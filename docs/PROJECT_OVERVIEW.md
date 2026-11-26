# LogCluster — Project Overview & Vision

## 1. Problem Statement
Modern enterprise architectures generate hundreds of millions of distributed log events across microservices, databases, load balancers, and containerized clusters. These streams are characterized by:
- **High Volume & Velocity**: Ingesting and querying raw strings is compute-intensive.
- **Extreme Noise**: Routine heartbeat checks, repetitive debug events, and static health probes drown out significant events.
- **Absence of Ground Truth Labels**: In real-world enterprise environments, logs do not come labeled with "attack" or "normal". Unsupervised pattern discovery and statistical anomaly detection are required.

## 2. Core Operational Workflow
LogCluster addresses this challenge through an unsupervised pipeline:
1. **Ingestion & Validation**: Safe file handling, mime checking, and streaming ingestion.
2. **Auto-Detection & Parsing**: Extracts timestamp, severity, service, and message tokens.
3. **Template Extraction**: Replaces variable entities (IPs, UUIDs, numbers, file paths) with `<*>` wildcards while preserving original logs.
4. **TF-IDF Feature Space**: Generates an L2-normalized sparse vector matrix using word and character n-grams.
5. **Multi-Model Clustering**: Groups structural patterns using K-Means, DBSCAN, or Hierarchical Agglomerative clustering.
6. **Unsupervised Anomaly Detection**: Evaluates Isolation Forest and Local Outlier Factor (LOF) models to identify rare structural and density deviations.
7. **2D Dimensionality Reduction**: Projects high-dimensional feature spaces into interactive 2D coordinates using TruncatedSVD and t-SNE.
8. **Interactive Investigation Console**: Empowers site reliability engineers (SREs) and security analysts to search, drill down, compare models, and export executive reports.

## 3. Academic & Industry Context
- **Academic Context**: Developed for INT396 (Unsupervised Learning), covering Units I–VI: distance metrics, partition clustering, density clustering, agglomerative hierarchies, manifold learning, and outlier detection.
- **Industry Context**: Inspired by observability platforms (Datadog, Dynatrace, Honeycomb, Elastic), engineered to run locally without external cloud dependencies or paid APIs.
