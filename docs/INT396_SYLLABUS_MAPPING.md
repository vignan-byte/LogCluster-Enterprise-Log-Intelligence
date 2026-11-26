# INT396 Unsupervised Learning — Syllabus Alignment & Academic Mapping

**Course:** INT396 — Unsupervised Learning (2026–27)  
**Group:** 5  
**Project:** LogCluster — Enterprise Log Intelligence Platform  

---

## Unit-by-Unit Alignment Matrix

| Syllabus Unit | Key Theoretical Topics | Platform Implementation & Evidence | Code Location |
|---------------|------------------------|------------------------------------|---------------|
| **Unit I: Foundations & Distance Measures** | Unsupervised learning paradigm, similarity & distance metrics, vector spaces, real-world unlabeled pattern discovery. | • Cosine distance and L2-normalized TF-IDF vector space.<br>• Entity cleaner & template extractor.<br>• Mathematical equivalence between Euclidean distance squared and Cosine distance on normalized vectors. | `app/ml/features/vectorizer.py`<br>`app/ml/preprocessing/cleaner.py` |
| **Unit II: Partitioning Clustering & Validation** | K-Means, K-Medoids, k-means++ initialization, within-cluster inertia, Silhouette Score, Davies-Bouldin Index. | • `KMeansClusterer` with k-means++ and convergence tracking.<br>• True cluster medoid calculation (actual log closest to centroid).<br>• `ClusteringMetricsEvaluator` computing Silhouette, Davies-Bouldin, and Calinski-Harabasz metrics.<br>• Explicit handling of undefined metrics ($k < 2$). | `app/ml/clustering/kmeans_clusterer.py`<br>`app/ml/evaluation/metrics.py` |
| **Unit III: Density & Hierarchical Clustering** | Density-based clustering (DBSCAN), core/border/noise points, Agglomerative hierarchical clustering, linkage criteria. | • `DBSCANClusterer` with cosine metric, core points count, and noise percentage.<br>• `HierarchicalClusterer` supporting Average, Complete, and Single linkages.<br>• Theoretical explanation of why Ward linkage is invalid with cosine distance. | `app/ml/clustering/dbscan_clusterer.py`<br>`app/ml/clustering/hierarchical_clusterer.py` |
| **Unit IV: Dimensionality Reduction & Manifold Learning** | PCA, SVD, t-SNE, preserving variance vs preserving local neighborhoods. | • `TruncatedSVD` (sparse PCA) calculating explained variance ratio without dense conversion.<br>• `t-SNE` non-linear 2D projection with adaptive perplexity.<br>• Interactive 2D scatter visualization with cluster/anomaly/severity color coding. | `app/ml/reduction/reducer.py`<br>`src/components/ScatterPlot2D.tsx` |
| **Unit V: Unsupervised Anomaly Detection** | Isolation Forest, Local Outlier Factor (LOF), density-based anomalies, cybersecurity and operational telemetry. | • `IsolationForestDetector` computing tree partition path lengths with [0, 1] normalized scores.<br>• `LOFDetector` modeling local density divergence.<br>• Detection of brute-force bursts, SQL injection, pool timeouts, and privilege escalation. | `app/ml/anomaly/isolation_forest.py`<br>`app/ml/anomaly/local_outlier_factor.py` |
| **Unit VI: Evaluation, Interpretability & Workflow** | Internal validation, stability, model comparison, ethical considerations, end-to-end pipelines. | • Model Comparison Lab comparing all 5 algorithms on identical feature sets.<br>• Contextual attribution separating template rarity vs content novelty.<br>• Statistical Caveat Banner clarifying that statistical anomalies do not equal confirmed incidents.<br>• End-to-end automated pipelines. | `src/pages/ModelComparisonPage.tsx`<br>`app/ml/anomaly/context_analyzer.py`<br>`reports/PERFORMANCE_REPORT.md` |

---

## Pedagogical Note on Association Rule Mining
Association rule mining (Apriori, FP-Growth) is designed for discrete market-basket transaction sets. In high-dimensional continuous TF-IDF log representations, clustering and tree-based density estimation provide vastly superior signal-to-noise ratios. Arbitrary basket extraction was deliberately avoided in favor of rigorous unsupervised clustering and density modeling.
