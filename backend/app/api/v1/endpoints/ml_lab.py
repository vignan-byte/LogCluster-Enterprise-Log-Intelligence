import math
import numpy as np
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Query, Body, Depends
from sqlalchemy.orm import Session
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans
from sklearn.ensemble import IsolationForest
from sklearn.decomposition import TruncatedSVD
from sklearn.metrics import silhouette_score, davies_bouldin_score

from app.db.session import get_db
from app.models.dataset import Dataset
from app.models.log_record import LogRecord
from app.models.user import UserAccount
from app.core.security import assert_dataset_read_access, get_optional_user
from app.ml.preprocessing.cleaner import LogCleaner
from app.ml.advisory.model_advisor import ModelAdvisor
from app.services.nexus_demo_service import NexusDemoService

router = APIRouter()

DEFAULT_SAMPLE_LOGS = [
    "2026-11-26 12:00:01.120 [INFO] auth-service: User user_101 authenticated successfully via OAuth2 Bearer token from IP 192.168.1.45",
    "2026-11-26 12:00:01.185 [INFO] auth-service: User user_102 authenticated successfully via OAuth2 Bearer token from IP 192.168.1.88",
    "2026-11-26 12:00:02.340 [INFO] order-service: Order ord-88124 created for user user_101 totaling $149.99 in 65ms",
    "2026-11-26 12:00:02.410 [INFO] order-service: Order ord-88125 created for user user_102 totaling $89.50 in 58ms",
    "2026-11-26 12:00:03.112 [INFO] payment-service: Payment intent pi_99a8b captured successfully via StripeGateway gateway in 120ms",
    "2026-11-26 12:00:03.205 [INFO] payment-service: Payment intent pi_99a8c captured successfully via StripeGateway gateway in 115ms",
    "2026-11-26 12:00:04.500 [INFO] db-service: Executed SELECT on table 'orders' returning 12 rows in 12ms",
    "2026-11-26 12:00:04.560 [INFO] db-service: Executed SELECT on table 'users' returning 1 rows in 8ms",
    "2026-11-26 12:00:05.100 [WARN] auth-service: Failed authentication for user user_999 from 185.220.101.5: password mismatch",
    "2026-11-26 12:00:05.450 [CRITICAL] db-service: Failed to acquire connection from pool 'primary_cluster' after 5000ms: active=100/100, pending_waiters=42",
    "2026-11-26 12:00:06.120 [CRITICAL] api-gateway: HTTP POST /api/v1/orders failed status=504 Gateway Timeout: upstream order-service unresponsive"
]

@router.post("/inspect")
def inspect_ml_pipeline(
    custom_logs: Optional[List[str]] = Body(None),
    dataset_id: Optional[str] = Query(None),
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db)
):
    """
    Executes the comprehensive 8-stage ML Pipeline Inspector:
    Stage 1: Raw Input -> Stage 2: Preprocessing -> Stage 3: Feature Engineering ->
    Stage 4: Similarity Calculation -> Stage 5: Clustering Pipeline -> Stage 6: Anomaly Detection ->
    Stage 7: Dimensionality Reduction -> Stage 8: Final Interpretation.
    """
    logs_to_process = custom_logs or []

    if not logs_to_process and dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        assert_dataset_read_access(ds, user)
        records = db.query(LogRecord).filter(LogRecord.dataset_id == dataset_id).limit(50).all()
        logs_to_process = [r.message for r in records]

    if not logs_to_process or len(logs_to_process) < 4:
        logs_to_process = DEFAULT_SAMPLE_LOGS

    n = len(logs_to_process)

    # Stage 1: Raw Input
    stage_1_raw = [
        {"line_number": i + 1, "raw_text": line, "char_length": len(line)}
        for i, line in enumerate(logs_to_process)
    ]

    # Stage 2: Preprocessing & Variable Masking
    stage_2_clean = []
    cleaned_texts = []
    templates = []
    for i, line in enumerate(logs_to_process):
        cleaned = LogCleaner.clean(line)
        template = LogCleaner.extract_template(line)
        cleaned_texts.append(cleaned)
        templates.append(template)
        stage_2_clean.append({
            "line_number": i + 1,
            "original": line,
            "sanitized": cleaned,
            "template": template
        })

    # Stage 3: Feature Engineering (TF-IDF)
    vectorizer = TfidfVectorizer(max_features=100, min_df=1, token_pattern=r"(?u)\b\w+\b")
    X = vectorizer.fit_transform(cleaned_texts)
    vocab = vectorizer.get_feature_names_out().tolist()
    idf = vectorizer.idf_.tolist()

    idf_table = [
        {"term": term, "idf_weight": round(weight, 3)}
        for term, weight in sorted(zip(vocab, idf), key=lambda x: x[1], reverse=True)[:20]
    ]

    stage_3_features = {
        "vocabulary_size": len(vocab),
        "matrix_shape": [X.shape[0], X.shape[1]],
        "matrix_sparsity_pct": round((1.0 - (X.nnz / (X.shape[0] * X.shape[1]))) * 100.0, 1),
        "top_idf_terms": idf_table,
        "sample_vector_features": [
            {"term": vocab[idx], "tfidf_score": round(val, 3)}
            for idx, val in zip(X[0].indices, X[0].data)
        ][:8]
    }

    # Stage 4: Similarity Calculation (between first 2 distinct messages)
    msg_a = cleaned_texts[0]
    msg_b = cleaned_texts[1] if len(cleaned_texts) > 1 else cleaned_texts[0]
    vec_a = X[0].toarray()[0]
    vec_b = X[1].toarray()[0] if X.shape[0] > 1 else vec_a

    dot_prod = float(np.dot(vec_a, vec_b))
    norm_a = float(np.linalg.norm(vec_a)) or 1.0
    norm_b = float(np.linalg.norm(vec_b)) or 1.0
    cosine_sim = round(dot_prod / (norm_a * norm_b), 4)
    euclidean_dist = round(float(np.linalg.norm(vec_a - vec_b)), 4)

    tokens_a = set(msg_a.split())
    tokens_b = set(msg_b.split())
    jaccard_sim = round(len(tokens_a.intersection(tokens_b)) / max(1, len(tokens_a.union(tokens_b))), 4)

    stage_4_similarity = {
        "compared_messages": {
            "message_1": msg_a,
            "message_2": msg_b
        },
        "cosine_similarity": cosine_sim,
        "euclidean_distance": euclidean_dist,
        "jaccard_similarity": jaccard_sim,
        "shared_terms": list(tokens_a.intersection(tokens_b)),
        "unique_to_message_1": list(tokens_a - tokens_b),
        "unique_to_message_2": list(tokens_b - tokens_a),
        "mathematical_formula": "cos(θ) = (A · B) / (||A|| * ||B||)"
    }

    # Stage 5: Clustering Pipeline (K-Means, k=3 or min(k, N-1))
    k = min(4, max(2, n // 3))
    kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
    cluster_labels = kmeans.fit_predict(X).tolist()

    sil_score = None
    db_index = None
    if len(set(cluster_labels)) > 1 and n > k:
        sil_score = round(float(silhouette_score(X, cluster_labels)), 3)
        db_index = round(float(davies_bouldin_score(X.toarray(), cluster_labels)), 3)

    cluster_counts = {str(c): cluster_labels.count(c) for c in range(k)}

    stage_5_clustering = {
        "algorithm": "KMeans",
        "k_clusters": k,
        "cluster_distribution": cluster_counts,
        "inertia": round(float(kmeans.inertia_), 3),
        "silhouette_score": sil_score,
        "davies_bouldin_index": db_index,
        "assigned_labels": cluster_labels
    }

    # Stage 6: Anomaly Detection (Isolation Forest)
    iso = IsolationForest(contamination=0.15, random_state=42)
    iso_preds = iso.fit_predict(X).tolist()  # -1 = anomaly, 1 = normal
    raw_scores = iso.score_samples(X)
    # Normalize to [0, 1] suspiciousness
    min_sc = float(np.min(raw_scores))
    max_sc = float(np.max(raw_scores))
    norm_scores = [round(float(1.0 - ((s - min_sc) / max(0.001, (max_sc - min_sc)))), 3) for s in raw_scores]

    anomalous_indices = [i for i, p in enumerate(iso_preds) if p == -1]

    stage_6_anomaly = {
        "algorithm": "IsolationForest",
        "contamination": 0.15,
        "anomalies_detected": len(anomalous_indices),
        "anomalous_line_numbers": [i + 1 for i in anomalous_indices],
        "anomaly_scores_per_record": norm_scores
    }

    # Stage 7: Dimensionality Reduction (TruncatedSVD 2D)
    svd = TruncatedSVD(n_components=2, random_state=42)
    coords_2d = svd.fit_transform(X).tolist()
    explained_var = round(float(np.sum(svd.explained_variance_ratio_)) * 100.0, 1)

    stage_7_reduction = {
        "method": "TruncatedSVD",
        "target_dimensions": 2,
        "explained_variance_pct": explained_var,
        "projected_points": [
            {
                "line_number": i + 1,
                "x": round(float(pt[0]), 3),
                "y": round(float(pt[1]), 3),
                "cluster": cluster_labels[i],
                "is_anomaly": iso_preds[i] == -1,
                "anomaly_score": norm_scores[i]
            }
            for i, pt in enumerate(coords_2d)
        ]
    }

    # Stage 8: Final Interpretation
    stage_8_interpretation = {
        "cluster_summary": f"Partitioned {n} operational events into {k} clusters with silhouette {sil_score}.",
        "anomaly_verdict": f"Flagged {len(anomalous_indices)} events exceeding suspiciousness threshold.",
        "top_anomaly": {
            "line_number": anomalous_indices[0] + 1 if anomalous_indices else None,
            "message": logs_to_process[anomalous_indices[0]] if anomalous_indices else None,
            "suspiciousness": norm_scores[anomalous_indices[0]] if anomalous_indices else None
        }
    }

    return {
        "stage_1_raw_input": stage_1_raw,
        "stage_2_preprocessing": stage_2_clean,
        "stage_3_feature_engineering": stage_3_features,
        "stage_4_similarity_calculation": stage_4_similarity,
        "stage_5_clustering_pipeline": stage_5_clustering,
        "stage_6_anomaly_detection": stage_6_anomaly,
        "stage_7_dimensionality_reduction": stage_7_reduction,
        "stage_8_final_interpretation": stage_8_interpretation
    }


@router.post("/similarity")
def calculate_pairwise_similarity(
    message_a: str = Body(..., embed=True),
    message_b: str = Body(..., embed=True)
):
    """
    Computes exact Cosine, Euclidean, and Jaccard metrics between 2 messages,
    demonstrating step-by-step vector arithmetic and shared/unique token partitions.
    """
    cleaned_a = LogCleaner.clean(message_a)
    cleaned_b = LogCleaner.clean(message_b)

    vec = TfidfVectorizer(token_pattern=r"(?u)\b\w+\b")
    X = vec.fit_transform([cleaned_a, cleaned_b])
    vocab = vec.get_feature_names_out().tolist()

    vec_a = X[0].toarray()[0]
    vec_b = X[1].toarray()[0]

    dot_prod = float(np.dot(vec_a, vec_b))
    norm_a = float(np.linalg.norm(vec_a)) or 1.0
    norm_b = float(np.linalg.norm(vec_b)) or 1.0
    cosine = round(dot_prod / (norm_a * norm_b), 4)
    euclidean = round(float(np.linalg.norm(vec_a - vec_b)), 4)

    set_a = set(cleaned_a.split())
    set_b = set(cleaned_b.split())
    jaccard = round(len(set_a.intersection(set_b)) / max(1, len(set_a.union(set_b))), 4)

    shared_tokens = sorted(list(set_a.intersection(set_b)))
    unique_a = sorted(list(set_a - set_b))
    unique_b = sorted(list(set_b - set_a))

    return {
        "cleaned_a": cleaned_a,
        "cleaned_b": cleaned_b,
        "metrics": {
            "cosine_similarity": cosine,
            "euclidean_distance": euclidean,
            "jaccard_similarity": jaccard
        },
        "step_by_step_arithmetic": {
            "dot_product": round(dot_prod, 4),
            "norm_vector_a": round(norm_a, 4),
            "norm_vector_b": round(norm_b, 4),
            "cosine_formula": f"{round(dot_prod, 4)} / ({round(norm_a, 4)} * {round(norm_b, 4)}) = {cosine}"
        },
        "token_analysis": {
            "shared_tokens": shared_tokens,
            "unique_to_a": unique_a,
            "unique_to_b": unique_b
        }
    }


@router.post("/advisor/analyze")
def analyze_and_recommend(
    custom_logs: Optional[List[str]] = Body(None),
    dataset_id: Optional[str] = Query(None),
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db)
):
    """
    Analyzes log dataset topology, vocabulary sparsity, and noise ratio to recommend
    optimal clustering and anomaly detection algorithms with computational complexity tradeoffs.
    """
    texts = custom_logs or []

    if not texts and dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        assert_dataset_read_access(ds, user)
        records = db.query(LogRecord).filter(LogRecord.dataset_id == dataset_id).limit(1000).all()
        texts = [r.message for r in records]

    if not texts:
        # Fallback to sample synthetic logs
        events = NexusDemoService.generate_batch(count=120)
        texts = [e["message"] for e in events]

    recommendation = ModelAdvisor.recommend(texts)
    return recommendation


@router.post("/association-rules")
def mine_association_rules(
    custom_logs: Optional[List[str]] = Body(None),
    dataset_id: Optional[str] = Query(None),
    window_size: int = Query(default=5, ge=2, le=20),
    min_support: float = Query(default=0.08, ge=0.01, le=1.0),
    min_confidence: float = Query(default=0.40, ge=0.05, le=1.0),
    user: Optional[UserAccount] = Depends(get_optional_user),
    db: Session = Depends(get_db)
):
    """
    Executes Association Rule Mining (Support, Confidence, Lift) across sliding sequence windows.
    Discovers correlated log event patterns, microservice fault cascades, and failure precursors.
    """
    from collections import defaultdict
    import re

    texts: List[str] = custom_logs or []
    if not texts and dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        assert_dataset_read_access(ds, user)
        records = db.query(LogRecord).filter(LogRecord.dataset_id == dataset_id).order_by(LogRecord.line_number.asc()).limit(500).all()
        texts = [f"[{r.service}] {LogCleaner.extract_template(r.message)}" for r in records]

    if not texts:
        # Provide rich realistic synthetic sequence of microservice cascading operations
        events = NexusDemoService.generate_batch(count=120, scenario="DATABASE_CONNECTION_POOL_EXHAUSTION")
        texts = [f"[{e.get('service', 'unknown')}] {e.get('level', 'INFO')}: {LogCleaner.extract_template(e.get('message', ''))}" for e in events]

    # Convert each log message to concise token items (Service + Key Template Tokens)
    def log_to_items(line: str) -> List[str]:
        items = set()
        svc_match = re.search(r"\[([a-zA-Z0-9_-]+)\]", line)
        if svc_match:
            items.add(f"svc:{svc_match.group(1)}")
        lvl_match = re.search(r"\b(INFO|WARN|WARNING|ERROR|CRITICAL|FATAL)\b", line)
        if lvl_match:
            items.add(f"lvl:{lvl_match.group(1).upper()}")
        
        # Add key operational keywords
        clean_line = LogCleaner.clean(line).lower()
        for kw in ["timeout", "connection", "pool", "exhaustion", "auth", "token", "order", "payment", "slow", "retry", "deadlock", "fail", "success"]:
            if kw in clean_line:
                items.add(f"kw:{kw}")
        return sorted(list(items))

    transactions = []
    # Create sliding windows of size `window_size`
    step = max(1, window_size // 2)
    for i in range(0, max(1, len(texts) - window_size + 1), step):
        window = texts[i:i + window_size]
        window_items = set()
        for log in window:
            for itm in log_to_items(log):
                window_items.add(itm)
        if window_items:
            transactions.append(window_items)

    total_transactions = len(transactions)
    if total_transactions == 0:
        return {"total_windows": 0, "rules": []}

    # 1. Count individual item frequencies
    item_counts = defaultdict(int)
    for txn in transactions:
        for itm in txn:
            item_counts[itm] += 1

    frequent_1_items = {
        itm: count / total_transactions
        for itm, count in item_counts.items()
        if (count / total_transactions) >= min_support
    }

    # 2. Count pairwise co-occurrences
    pair_counts = defaultdict(int)
    frequent_items_list = list(frequent_1_items.keys())
    for txn in transactions:
        present = [itm for itm in frequent_items_list if itm in txn]
        for idx_a in range(len(present)):
            for idx_b in range(idx_a + 1, len(present)):
                pair = tuple(sorted([present[idx_a], present[idx_b]]))
                pair_counts[pair] += 1

    # 3. Generate association rules A -> B and B -> A
    rules = []
    for (itm_a, itm_b), count in pair_counts.items():
        support_ab = count / total_transactions
        if support_ab < min_support:
            continue

        supp_a = frequent_1_items[itm_a]
        supp_b = frequent_1_items[itm_b]

        # Rule A -> B
        conf_a_b = support_ab / max(0.0001, supp_a)
        lift_a_b = conf_a_b / max(0.0001, supp_b)
        if conf_a_b >= min_confidence:
            rules.append({
                "antecedent": [itm_a],
                "consequent": [itm_b],
                "support": round(support_ab, 3),
                "confidence": round(conf_a_b, 3),
                "lift": round(lift_a_b, 3),
                "interpretation": f"When '{itm_a}' occurs in a sequence window, '{itm_b}' follows with {round(conf_a_b*100, 1)}% confidence ({round(lift_a_b, 2)}x greater than chance)."
            })

        # Rule B -> A
        conf_b_a = support_ab / max(0.0001, supp_b)
        lift_b_a = conf_b_a / max(0.0001, supp_a)
        if conf_b_a >= min_confidence:
            rules.append({
                "antecedent": [itm_b],
                "consequent": [itm_a],
                "support": round(support_ab, 3),
                "confidence": round(conf_b_a, 3),
                "lift": round(lift_b_a, 3),
                "interpretation": f"When '{itm_b}' occurs in a sequence window, '{itm_a}' follows with {round(conf_b_a*100, 1)}% confidence ({round(lift_b_a, 2)}x greater than chance)."
            })

    # Sort rules by Lift descending then Confidence descending
    rules.sort(key=lambda r: (r["lift"], r["confidence"]), reverse=True)

    return {
        "total_windows_analyzed": total_transactions,
        "window_size": window_size,
        "min_support_threshold": min_support,
        "min_confidence_threshold": min_confidence,
        "frequent_patterns_found": len(rules),
        "rules": rules[:30]
    }

