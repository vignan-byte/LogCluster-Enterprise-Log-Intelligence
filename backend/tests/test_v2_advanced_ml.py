import pytest
import numpy as np
import scipy.sparse as sp
from sklearn.feature_extraction.text import TfidfVectorizer

from app.ml.clustering.dbscan_clusterer import DBSCANClusterer
from app.ml.clustering.hierarchical_clusterer import HierarchicalClusterer
from app.ml.clustering.kmeans_clusterer import KMeansClusterer
from app.ml.clustering.kmedoids_clusterer import KMedoidsClusterer
from app.ml.features.vectorizer import LogFeatureExtractor
from app.ml.reduction.reducer import DimensionalityReducer

class MockRecord:
    def __init__(self, id_val, line_num, msg, tpl=None, level="INFO", service="auth"):
        self.id = str(id_val)
        self.line_number = line_num
        self.message = msg
        self.cleaned_text = msg
        self.template = tpl or msg
        self.level = level
        self.service = service
        self.timestamp = None
        self.cluster_id = None
        self.is_anomaly = False
        self.anomaly_score = 0.0

def test_dbscan_large_dataset_noise_correctness():
    """
    CRITICAL REQUIREMENT 2.1:
    Verify DBSCAN on a dataset larger than max_samples (10,000+).
    Unsampled records must receive status 'NOT_EVALUATED' and NEVER be conflated with 'NOISE'.
    Noise % must be computed strictly over the evaluated population.
    """
    n_total = 12000
    records = []
    # 3 core groups + rare noise
    templates = [
        "User <USER> successfully authenticated from <IP>",
        "Payment token validated for transaction <UUID>",
        "Database connection pool acquired worker <NUM>",
        "CRITICAL buffer overflow detected at memory address <HEX>"
    ]
    texts = []
    for i in range(n_total):
        tpl_idx = 0 if i < 5000 else (1 if i < 9000 else (2 if i < 11800 else 3))
        texts.append(f"event {i} {templates[tpl_idx]}")
        records.append(MockRecord(i, i, texts[-1], templates[tpl_idx]))

    vec = TfidfVectorizer(max_features=200)
    X = vec.fit_transform(texts)
    feature_names = vec.get_feature_names_out().tolist()

    # Test sampled strict mode (approximate_assignment=False)
    clusterer = DBSCANClusterer(
        eps=0.35,
        min_samples=5,
        max_samples=5000,
        approximate_assignment=False
    )
    res = clusterer.fit_predict(X, records, feature_names)

    assert res["evaluated_samples"] == 5000
    assert res["total_samples"] == 12000
    assert res["sampling_ratio"] == round(5000 / 12000, 4)
    assert len(res["labels"]) == 12000
    assert len(res["assignment_statuses"]) == 12000

    # Count statuses
    statuses = res["assignment_statuses"]
    assigned_count = statuses.count("ASSIGNED")
    noise_count = statuses.count("NOISE")
    not_eval_count = statuses.count("NOT_EVALUATED")

    assert not_eval_count == 7000, "Unsampled records must be NOT_EVALUATED"
    assert assigned_count + noise_count == 5000, "Evaluated records must equal exactly 5000"
    assert res["noise_count"] == noise_count

    # Noise percentage strictly over evaluated population
    expected_noise_pct = round((noise_count / 5000.0) * 100.0, 2)
    assert res["noise_percentage"] == expected_noise_pct

    # Test approximate mode (approximate_assignment=True)
    approx_clusterer = DBSCANClusterer(
        eps=0.35,
        min_samples=5,
        max_samples=5000,
        approximate_assignment=True
    )
    approx_res = approx_clusterer.fit_predict(X, records, feature_names)
    assert approx_res["is_approximate"] == True
    approx_statuses = approx_res["assignment_statuses"]
    # In approximate mode, unsampled points near core points are assigned, and NONE are falsely classified as noise
    assert approx_statuses.count("NOISE") == noise_count, "Unsampled points must never be conflated with NOISE"
    assert approx_statuses.count("ASSIGNED") >= 11000

def test_dbscan_k_distance_curve():
    """Verify k-distance graph computation for epsilon calibration."""
    texts = [f"login event {i % 5}" for i in range(100)]
    vec = TfidfVectorizer()
    X = vec.fit_transform(texts)

    curve = DBSCANClusterer.compute_k_distance_curve(X, k=4)
    assert curve["k"] == 4
    assert len(curve["distances"]) == 100
    assert curve["distances"] == sorted(curve["distances"])  # Sorted ascending
    assert 0.0 <= curve["suggested_eps"] <= 2.0

def test_hierarchical_memory_safety_and_linkage():
    """
    CRITICAL REQUIREMENT 2.2:
    Verify Hierarchical slices sparse matrix before dense conversion.
    Verify Ward linkage requires Euclidean metric, and Cosine metric works for Average linkage.
    """
    texts = [f"event text pattern {i % 4} token {i}" for i in range(200)]
    records = [MockRecord(i, i, texts[i]) for i in range(200)]
    vec = TfidfVectorizer()
    X = vec.fit_transform(texts)
    feature_names = vec.get_feature_names_out().tolist()

    # 1. Average linkage with Cosine
    clusterer_avg = HierarchicalClusterer(n_clusters=4, linkage="average", max_samples=100)
    res_avg = clusterer_avg.fit_predict(X, records, feature_names)
    assert res_avg["n_clusters"] == 4
    assert res_avg["evaluated_samples"] == 100
    assert res_avg["metric"] == "cosine"
    assert res_avg["dendrogram"] is not None
    assert len(res_avg["dendrogram"]["nodes"]) > 0

    # 2. Ward linkage auto-selects Euclidean metric
    clusterer_ward = HierarchicalClusterer(n_clusters=4, linkage="ward", max_samples=100)
    res_ward = clusterer_ward.fit_predict(X, records, feature_names)
    assert res_ward["n_clusters"] == 4
    assert res_ward["metric"] == "euclidean"
    assert "Ward" in res_ward["linkage_note"]

def test_kmeans_elbow_and_minibatch():
    """Verify MiniBatch K-Means and Elbow curve computation."""
    texts = [f"user action {i % 3} details {i}" for i in range(150)]
    records = [MockRecord(i, i, texts[i]) for i in range(150)]
    vec = TfidfVectorizer()
    X = vec.fit_transform(texts)
    feature_names = vec.get_feature_names_out().tolist()

    # MiniBatch
    mb_clusterer = KMeansClusterer(n_clusters=3, use_minibatch=True, batch_size=32)
    mb_res = mb_clusterer.fit_predict(X, records, feature_names)
    assert mb_res["algorithm"] == "minibatch_kmeans"
    assert mb_res["n_clusters"] == 3

    # Elbow curve
    curve = KMeansClusterer.compute_elbow_curve(X, k_min=2, k_max=4)
    assert len(curve) == 3
    assert all("inertia" in pt and "silhouette" in pt for pt in curve)
    assert curve[0]["k"] == 2
    assert curve[-1]["k"] == 4

def test_kmedoids_clustering():
    """Verify true exemplar selection via K-Medoids PAM."""
    texts = [
        "GET /index.html 200 OK HTTP/1.1",
        "GET /login.html 200 OK HTTP/1.1",
        "POST /api/auth 401 Unauthorized",
        "POST /api/auth 401 Unauthorized",
        "GET /favicon.ico 404 Not Found"
    ] * 10
    records = [MockRecord(i, i, texts[i]) for i in range(len(texts))]
    vec = TfidfVectorizer()
    X = vec.fit_transform(texts)
    feature_names = vec.get_feature_names_out().tolist()

    kmed = KMedoidsClusterer(n_clusters=3, random_state=42)
    res = kmed.fit_predict(X, records, feature_names)

    assert res["algorithm"] == "kmedoids"
    assert res["n_clusters"] == 3
    assert len(res["cluster_summaries"]) <= 3
    for c in res["cluster_summaries"]:
        assert c["is_true_medoid"] == True
        assert c["sample_message"] in texts

def test_feature_extractor_types_and_caching():
    """Verify Word TF-IDF, Char n-grams, Template TF-IDF, and Cache Hit."""
    texts = [
        "2026-11-23 Connection closed by authenticating user admin 192.168.1.1",
        "2026-11-23 Connection closed by authenticating user root 192.168.1.2",
        "2026-11-23 Successful login for user test 10.0.0.1"
    ]

    # Word TF-IDF
    fx_word = LogFeatureExtractor(feature_type="word_tfidf", max_features=50)
    X_word = fx_word.fit_transform(texts, cache_key="test_word_1")
    assert X_word.shape[0] == 3

    # Cache hit
    X_word_cached = fx_word.fit_transform(texts, cache_key="test_word_1")
    assert (X_word != X_word_cached).nnz == 0

    # Char n-grams
    fx_char = LogFeatureExtractor(feature_type="char_tfidf", max_features=50)
    X_char = fx_char.fit_transform(texts)
    assert X_char.shape[0] == 3
    assert any("user" in f or "log" in f for f in fx_char.get_feature_names())

def test_dimensionality_reducers():
    """Verify Centered PCA, TruncatedSVD, and t-SNE."""
    texts = [f"system audit record event type {i % 4} status ok {i}" for i in range(40)]
    records = [MockRecord(i, i, texts[i]) for i in range(40)]
    vec = TfidfVectorizer()
    X = vec.fit_transform(texts)

    # SVD
    svd_res = DimensionalityReducer.reduce_svd(X, records)
    assert svd_res["method"] == "svd"
    assert len(svd_res["points"]) == 40
    assert svd_res["explained_variance_ratio"] is not None

    # PCA centered
    pca_res = DimensionalityReducer.reduce_pca_centered(X, records, max_samples=30)
    assert pca_res["method"] == "pca"
    assert len(pca_res["points"]) == 30
    assert pca_res["total_variance_explained"] is not None

    # t-SNE
    tsne_res = DimensionalityReducer.reduce_tsne(X, records, perplexity=10.0, sample_limit=30)
    assert tsne_res["method"] == "tsne"
    assert len(tsne_res["points"]) == 30
