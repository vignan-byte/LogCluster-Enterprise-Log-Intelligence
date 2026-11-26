# LogCluster V2.0 — Machine Learning Pipeline & Theoretical Foundations

## 1. Text Preprocessing & Template Extraction
Unsupervised log analysis requires separating invariant syntax patterns (the template) from dynamic variables (IP addresses, transaction IDs, timestamps, user IDs, ports, file paths).

### Template Wildcard Extraction
The `LogCleaner` regex pipeline identifies dynamic entities and substitutes `<*>` tokens:
- **IP Addresses**: `\b(?:\d{1,3}\.){3}\d{1,3}\b` $\to$ `<*>`
- **UUIDs**: `\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}...` $\to$ `<*>`
- **Hex addresses**: `0x[0-9a-fA-F]+` $\to$ `<*>`
- **Numbers & Ports**: `\b\d+\b` $\to$ `<*>`
- **Paths & URLs**: `https?://...` $\to$ `<*>`

```text
Original:   2026-11-22 10:30:15.123 ERROR Failed login for user_0481 from 192.168.1.10:8080
Template:   ERROR Failed login for <*> from <*>
Cleaned:    failed login for user num from ip port
```

Both original raw text and extracted templates are persisted in the database for forensics and explainability.

---

## 2. Multi-Modal Feature Lab & Vector Space

`LogFeatureExtractor` converts logs into sparse feature spaces across three representation paradigms:

1. **Word TF-IDF (`word_tfidf`)**:
   Standard lexical n-grams (unigrams and bigrams). Suited for general system messages and structured event fields.
   $$\text{TF-IDF}(t, d, D) = \text{TF}(t, d) \times \log\left(\frac{1 + |D|}{1 + |\{d \in D : t \in d\}|}\right) + 1$$
   - **Sublinear TF Scaling**: Replaces raw term frequency $f$ with $1 + \log(f)$ to prevent repetitive tokens from distorting distances.
   - **L2 Row Normalization**: Scales each vector such that $\|x\|_2 = 1$. In normalized space, Euclidean distance squared is directly proportional to Cosine distance:
   $$\|u - v\|_2^2 = 2 - 2(u \cdot v) = 2 \cdot \text{CosineDistance}(u, v)$$

2. **Character n-grams (`char_tfidf`)**:
   Sub-word boundary-aware character n-grams ($n \in [3, 5]$, `analyzer='char_wb'`). Extremely robust against obfuscation, shell injection, malformed SQL keywords, and encoded payloads.

3. **Template TF-IDF (`template_tfidf`)**:
   Operates strictly on the structural template abstractions, stripping all parameters to group logs purely by architectural event signature.

4. **In-Memory Feature Caching**:
   Feature artifacts $(X, \text{vocabulary})$ are cached by hash digest to eliminate redundant vectorization during hyperparameter sweeps.

---

## 3. Unsupervised Clustering Algorithms

### A. K-Means (`kmeans`) & MiniBatch K-Means (`minibatch_kmeans`)
- **Objective**: Minimize within-cluster sum of squares (inertia):
$$J = \sum_{k=1}^K \sum_{x \in C_k} \|x - \mu_k\|^2$$
- **Initialization**: `k-means++` selects initial seeds with probability proportional to squared distance from the nearest existing centroid.
- **MiniBatch K-Means**: Samples small random batches (default 1,024 events) per iteration, updating centroids with a learning rate schedule. Accelerates convergence by $3\times\text{--}5\times$ on 50,000+ event streams with minimal loss of clustering quality.
- **Elbow Diagnostics**: Evaluates inertia and silhouette scores across $k=2\dots 8$ to identify optimal cluster count.
- **Partition Stability**: Measures Adjusted Rand Index (ARI) across multiple random seeds; scores close to $1.0$ indicate high deterministic stability.

### B. K-Medoids PAM (`kmedoids`)
- **Objective**: Partitioning Around Medoids (PAM) with cosine metric.
- **True Exemplar Selection**: Unlike K-Means (which computes synthetic centroids), K-Medoids selects actual exemplar log records as the center of each cluster:
$$m_k = \arg\min_{y \in C_k} \sum_{x \in C_k} \text{CosineDistance}(x, y)$$
- Ensures every cluster center is an authentic log message that an engineer or analyst can inspect directly.

### C. DBSCAN (`dbscan`) — Exact & Approximate Mode
- **Metric**: Cosine distance ($1 - \cos(\theta)$), mathematically appropriate for sparse text spaces.
- **Defect Resolution**: Unsampled records are explicitly labeled `NOT_EVALUATED` and never conflated with `NOISE`.
- **Dual Processing Modes**:
  - **Exact Mode**: Runs full pairwise distance evaluation on datasets within sample limits ($N \le 10,000$).
  - **Approximate Mode**: Runs DBSCAN on a representative sample of 10,000 points, constructs a nearest-neighbor index over core samples, and projects unsampled points within $\epsilon$ into their nearest core cluster. Points exceeding $\epsilon$ remain `NOT_EVALUATED`.
- **$k$-Distance Knee Diagnostic**: Calculates sorted distance to the $k$-th nearest neighbor ($k=4$), indicating the optimal $\epsilon$ knee point.

### D. Hierarchical Agglomerative Clustering (`hierarchical`)
- **Memory Safety**: Slices the sparse matrix before dense conversion, preventing dense memory explosion on large log streams.
- **Mathematical Linkage Compatibility**:
  - `average`, `complete`, `single`: Cosine distance metric.
  - `ward`: Strictly requires Euclidean metric; automatically validated and enforced.
- **Real Dendrogram Generation**: Computes SciPy linkage matrix $Z$ and generates interactive hierarchical merge tree nodes `[cluster1, cluster2, distance, sample_count]`.

---

## 4. Unsupervised Anomaly Detection

### A. Isolation Forest (`isolation_forest`)
- **Mechanism**: Builds an ensemble of random partitioning isolation trees.
- **Hypothesis**: Anomalies are few and structurally distinct, requiring fewer random orthogonal splits to isolate in feature space.
- **Anomaly Score**:
$$s(x, n) = 2^{-\frac{E(h(x))}{c(n)}}$$
where $E(h(x))$ is the average path length across trees and $c(n)$ is the average path length of an unsuccessful search in a binary tree.
- Scores are normalized into $[0, 1]$ where $1.0$ represents maximum structural divergence.

### B. Local Outlier Factor (`lof`)
- **Mechanism**: Measures local density deviation of an event relative to its $k$-nearest neighbors.
- **Local Reachability Density**:
$$\text{lrd}_k(p) = \frac{|N_k(p)|}{\sum_{o \in N_k(p)} \text{reach-dist}_k(p, o)}$$
- Events with substantially lower local density than neighbors are flagged as density anomalies.

### C. Contextual Attribution (`LogContextAnalyzer`)
- **Template Rarity**: Frequency count $\le 2$ across the dataset.
- **Critical Severity**: Logger marked `CRITICAL` or `FATAL`.
- **Content Novelty**: Unusual token combinations identified by model decision function.

---

## 5. Dimensionality Reduction (SVD, PCA, t-SNE, UMAP)

- **TruncatedSVD**: Factorizes sparse matrix $X \approx U \Sigma V^T$ directly without centering, preserving vector sparsity and reporting explained variance ratio.
- **Centered PCA**: Mean-centered orthogonal variance projection on bounded dense sample.
- **t-SNE**: Non-linear manifold projection using Student-t distribution with adaptive perplexity.
- **UMAP**: Fuzzy simplicial set projection preserving both local and global manifold structure, with seamless fallback to t-SNE if `umap-learn` is absent.

---

## 6. Internal Validation Metrics & Edge Case Handling

- **Silhouette Coefficient**:
$$s(i) = \frac{b(i) - a(i)}{\max(a(i), b(i))}$$
Returns `null` with explanatory notes when $k < 2$ or when all points are noise, avoiding fabricated zero scores.
- **Davies-Bouldin Index**: Ratio of within-cluster scatter to between-cluster separation. Lower values indicate superior cluster compactness and isolation.
- **Calinski-Harabasz Index**: Ratio of between-cluster variance to within-cluster variance. Higher values indicate well-separated clusters.
- **Adjusted Rand Index (ARI)**: Evaluates pairwise cluster stability across multiple random seeds:
$$\text{ARI} = \frac{\text{RI} - E[\text{RI}]}{\max(\text{RI}) - E[\text{RI}]}$$
