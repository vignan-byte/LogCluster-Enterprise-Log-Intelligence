# Project Brief

**Course:** INT396 — Unsupervised Learning (2026–27)
**Group:** 5
**Name:** LogCluster — Universal Log Pattern Grouping for Enterprises

## Problem
Enterprise logs are high-volume, noisy, and often unlabeled. Operators need to discover recurring event patterns, investigate rare or unusual messages, and visualize system behavior.

## Intended workflow
Ingest logs -> parse and normalize -> vectorize -> cluster -> detect anomalies -> evaluate -> visualize and investigate.

## Candidate methods (to validate, not assume)
- Text representation: TF-IDF and optionally sentence embeddings
- Clustering: K-Means, DBSCAN, optionally hierarchical clustering
- Anomaly detection: Isolation Forest and Local Outlier Factor
- Visualization: PCA and t-SNE, optionally UMAP
- Evaluation: silhouette score, Davies-Bouldin, cluster stability, runtime and qualitative review

## Product expectations
Professional accessible UI, meaningful log explorer, filtering, clustering analysis, anomaly drilldowns, robust APIs, testing, documentation, and reproducible local setup.

## Current status
Scaffold only. No production features, trained models, frontend application, or backend API are implemented yet.
