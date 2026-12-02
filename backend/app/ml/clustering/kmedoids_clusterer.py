import time
import numpy as np
import scipy.sparse as sp
from typing import List, Dict, Any, Optional
from sklearn.metrics import pairwise_distances
from app.ml.evaluation.metrics import ClusteringMetricsEvaluator
from app.ml.clustering.cluster_namer import generate_descriptive_cluster_name

class KMedoidsClusterer:
    """
    Partitioning Around Medoids (PAM) with cosine distance metric.
    Unlike K-Means (which computes synthetic centroids), K-Medoids selects actual
    exemplar log records as the center of each cluster, making results highly interpretable.
    """
    def __init__(
        self,
        n_clusters: int = 5,
        max_iter: int = 100,
        random_state: int = 42,
        max_samples: int = 2000
    ):
        self.n_clusters = n_clusters
        self.max_iter = max_iter
        self.random_state = random_state
        self.max_samples = max_samples

    def fit_predict(
        self,
        X: sp.csr_matrix,
        log_records: List[Any],
        feature_names: List[str]
    ) -> Dict[str, Any]:
        start_time = time.time()
        n_samples = X.shape[0]
        if n_samples == 0:
            raise ValueError("Cannot cluster an empty dataset.")

        effective_max = min(int(self.max_samples), 1500)
        is_sampled = n_samples > effective_max
        if is_sampled:
            rng = np.random.RandomState(self.random_state)
            eval_indices = rng.choice(n_samples, size=effective_max, replace=False)
            eval_sparse = X[eval_indices]
            eval_records = [log_records[i] for i in eval_indices]
            evaluated_count = effective_max
        else:
            eval_indices = np.arange(n_samples)
            eval_sparse = X
            eval_records = log_records
            evaluated_count = n_samples

        effective_k = min(self.n_clusters, evaluated_count)

        # Compute float32 cosine pairwise distance matrix for bounded sample (<= 9 MB)
        eval_f32 = eval_sparse.astype(np.float32) if sp.issparse(eval_sparse) else np.asarray(eval_sparse, dtype=np.float32)
        dist_matrix = pairwise_distances(eval_f32, metric="cosine").astype(np.float32, copy=False)

        # 1. Initialize medoids using k-means++ style heuristic on distance matrix
        np.random.seed(self.random_state)
        medoid_indices = [int(np.random.choice(evaluated_count))]
        for _ in range(1, effective_k):
            # Distance from each point to nearest chosen medoid
            min_dists = np.min(dist_matrix[:, medoid_indices], axis=1)
            probs = min_dists ** 2
            prob_sum = np.sum(probs)
            if prob_sum > 0:
                probs /= prob_sum
                next_medoid = int(np.random.choice(evaluated_count, p=probs))
            else:
                next_medoid = int(np.random.choice(evaluated_count))
            medoid_indices.append(next_medoid)

        medoid_indices = np.array(medoid_indices)

        # 2. Iterative optimization (PAM swap)
        labels = np.argmin(dist_matrix[:, medoid_indices], axis=1)
        best_cost = np.sum(np.min(dist_matrix[:, medoid_indices], axis=1))

        for iteration in range(self.max_iter):
            improved = False
            for k in range(effective_k):
                cluster_members = np.where(labels == k)[0]
                if len(cluster_members) == 0:
                    continue

                # Find candidate member in cluster k that minimizes intra-cluster distance sum
                sub_dists = dist_matrix[np.ix_(cluster_members, cluster_members)]
                costs = np.sum(sub_dists, axis=1)
                best_member_idx = cluster_members[np.argmin(costs)]

                if best_member_idx != medoid_indices[k]:
                    old_medoid = medoid_indices[k]
                    medoid_indices[k] = best_member_idx
                    new_labels = np.argmin(dist_matrix[:, medoid_indices], axis=1)
                    new_cost = np.sum(np.min(dist_matrix[:, medoid_indices], axis=1))

                    if new_cost < best_cost:
                        best_cost = new_cost
                        labels = new_labels
                        improved = True
                    else:
                        medoid_indices[k] = old_medoid

            if not improved:
                break

        duration_ms = (time.time() - start_time) * 1000.0

        # Build full status and label tracking:
        full_labels = [None] * n_samples
        full_statuses = ["NOT_EVALUATED"] * n_samples

        for idx, orig_i in enumerate(eval_indices):
            full_labels[orig_i] = int(labels[idx])
            full_statuses[orig_i] = "ASSIGNED"

        # Internal validation metrics
        eval_metrics = ClusteringMetricsEvaluator.evaluate(
            eval_sparse,
            labels,
            metric="cosine"
        )

        # Cluster summaries with actual medoids
        cluster_summaries = []
        for k in range(effective_k):
            k_mask = (labels == k)
            k_sub_indices = np.where(k_mask)[0]
            cluster_size = len(k_sub_indices)
            pct = round((cluster_size / evaluated_count * 100), 2)

            if cluster_size == 0:
                continue

            # Actual medoid record
            medoid_orig_idx = medoid_indices[k]
            medoid_record = eval_records[medoid_orig_idx]
            rec_id = getattr(medoid_record, "id", str(getattr(medoid_record, "line_number", "")))

            # Top terms from mean of cluster
            X_k = eval_sparse[k_sub_indices]
            mean_vec = np.asarray(X_k.mean(axis=0)).flatten()
            top_term_indices = np.argsort(mean_vec)[::-1][:6]
            top_terms = [feature_names[i] for i in top_term_indices if i < len(feature_names)]

            levels = [eval_records[i].level for i in k_sub_indices]
            services = [eval_records[i].service for i in k_sub_indices]
            dominant_level = max(set(levels), key=levels.count) if levels else "INFO"
            dominant_service = max(set(services), key=services.count) if services else "unknown"

            cluster_name = generate_descriptive_cluster_name(
                cluster_id=k,
                dominant_service=dominant_service,
                top_terms=top_terms,
                representative_template=getattr(medoid_record, "template", "") or medoid_record.message[:100],
                dominant_level=dominant_level
            )

            cluster_summaries.append({
                "cluster_id": k,
                "name": cluster_name,
                "size": cluster_size,
                "percentage": pct,
                "representative_template": getattr(medoid_record, "template", "") or medoid_record.message[:100],
                "top_terms": top_terms,
                "sample_log_id": rec_id,
                "sample_message": medoid_record.message[:250],
                "dominant_level": dominant_level,
                "dominant_service": dominant_service,
                "is_true_medoid": True
            })

        return {
            "algorithm": "kmedoids",
            "labels": full_labels,
            "assignment_statuses": full_statuses,
            "n_clusters": effective_k,
            "evaluated_samples": evaluated_count,
            "total_samples": n_samples,
            "sampling_ratio": round(evaluated_count / n_samples, 4),
            "is_approximate": is_sampled,
            "noise_count": 0,
            "noise_percentage": 0.0,
            "total_medoid_cost": round(float(best_cost), 4),
            "execution_time_ms": round(duration_ms, 2),
            "silhouette_score": eval_metrics.get("silhouette_score"),
            "davies_bouldin_index": eval_metrics.get("davies_bouldin_index"),
            "calinski_harabasz_index": eval_metrics.get("calinski_harabasz_index"),
            "metrics_notes": "; ".join(eval_metrics.get("notes", [])),
            "cluster_summaries": cluster_summaries
        }
