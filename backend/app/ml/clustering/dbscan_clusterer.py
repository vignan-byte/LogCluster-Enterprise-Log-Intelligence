import time
import numpy as np
import scipy.sparse as sp
from sklearn.cluster import DBSCAN
from sklearn.neighbors import NearestNeighbors
from typing import List, Dict, Any, Optional
from app.ml.evaluation.metrics import ClusteringMetricsEvaluator
from app.ml.clustering.cluster_namer import generate_descriptive_cluster_name

class DBSCANClusterer:
    def __init__(
        self,
        eps: float = 0.35,
        min_samples: int = 3,
        exact: bool = False,
        max_samples: int = 10000,
        approximate_assignment: bool = True
    ):
        self.eps = eps
        self.min_samples = min_samples
        self.exact = exact
        self.max_samples = max_samples
        self.approximate_assignment = approximate_assignment
        self.model = DBSCAN(eps=self.eps, min_samples=self.min_samples, metric="cosine")

    def fit_predict(
        self,
        X: sp.csr_matrix,
        log_records: List[Any],
        feature_names: List[str]
    ) -> Dict[str, Any]:
        start_time = time.time()
        n_samples = X.shape[0]
        if n_samples == 0:
            raise ValueError("Cannot run DBSCAN clustering on an empty dataset.")

        # Determine evaluation mode: exact vs. sampled
        is_sampled = (not self.exact) and (n_samples > self.max_samples)
        
        if is_sampled:
            np.random.seed(42)
            eval_indices = np.random.choice(n_samples, size=self.max_samples, replace=False)
            eval_X = X[eval_indices]
            eval_records = [log_records[i] for i in eval_indices]
            evaluated_count = self.max_samples
        else:
            eval_indices = np.arange(n_samples)
            eval_X = X
            eval_records = log_records
            evaluated_count = n_samples

        # Fit DBSCAN on evaluated population
        sub_labels = self.model.fit_predict(eval_X)
        duration_ms = (time.time() - start_time) * 1000.0

        # Build full status and label tracking:
        # statuses: ASSIGNED, NOISE, NOT_EVALUATED
        full_labels = [None] * n_samples
        full_statuses = ["NOT_EVALUATED"] * n_samples
        is_approx = [False] * n_samples

        for idx, orig_i in enumerate(eval_indices):
            lbl = int(sub_labels[idx])
            full_labels[orig_i] = lbl
            if lbl == -1:
                full_statuses[orig_i] = "NOISE"
            else:
                full_statuses[orig_i] = "ASSIGNED"

        # Unique valid clusters found in evaluated sample
        unique_eval_labels = sorted(list(set(sub_labels)))
        non_noise_clusters = [l for l in unique_eval_labels if l != -1]
        n_clusters = len(non_noise_clusters)

        # Core sample indices from fitted model
        core_sample_indices = getattr(self.model, "core_sample_indices_", [])
        n_core = len(core_sample_indices)

        # Approximate assignment for unsampled points (if enabled and clusters exist)
        if is_sampled and self.approximate_assignment and n_clusters > 0 and n_core > 0:
            core_X = eval_X[core_sample_indices]
            core_labels = sub_labels[core_sample_indices]
            
            # Find nearest core neighbor for unsampled points
            nn = NearestNeighbors(n_neighbors=1, metric="cosine")
            nn.fit(core_X)
            
            unsampled_mask = np.ones(n_samples, dtype=bool)
            unsampled_mask[eval_indices] = False
            unsampled_indices = np.where(unsampled_mask)[0]
            
            if len(unsampled_indices) > 0:
                chunk_size = 5000
                for start_idx in range(0, len(unsampled_indices), chunk_size):
                    chunk_sub_indices = unsampled_indices[start_idx : start_idx + chunk_size]
                    chunk_X = X[chunk_sub_indices]
                    distances, indices = nn.kneighbors(chunk_X)
                    
                    for k, orig_i in enumerate(chunk_sub_indices):
                        dist = float(distances[k][0])
                        if dist <= self.eps:
                            assigned_cluster = int(core_labels[indices[k][0]])
                            full_labels[orig_i] = assigned_cluster
                            full_statuses[orig_i] = "ASSIGNED"
                            is_approx[orig_i] = True
                        else:
                            # CRITICAL FIX: NEVER label unprocessed/far points as noise!
                            full_labels[orig_i] = None
                            full_statuses[orig_i] = "NOT_EVALUATED"

        # Count true noise ONLY on evaluated points
        true_noise_count = int(np.sum(sub_labels == -1))
        # Noise percentage relative to evaluated sample ONLY
        noise_percentage = round((true_noise_count / evaluated_count * 100), 2) if evaluated_count > 0 else 0.0

        # Internal validation metrics on evaluated sample
        eval_metrics = ClusteringMetricsEvaluator.evaluate(eval_X, sub_labels, metric="cosine")

        # Cluster summaries & representative medoids
        cluster_summaries = []
        for cid in non_noise_clusters:
            # Mask on evaluated subset
            c_mask = (sub_labels == cid)
            c_sub_indices = np.where(c_mask)[0]
            cluster_size = len(c_sub_indices)
            pct = round((cluster_size / evaluated_count * 100), 2)

            X_c = eval_X[c_sub_indices]
            mean_vec = np.asarray(X_c.mean(axis=0)).flatten()
            top_term_indices = np.argsort(mean_vec)[::-1][:6]
            top_terms = [feature_names[i] for i in top_term_indices if i < len(feature_names)]

            sims = X_c.dot(mean_vec)
            best_sub_idx = int(np.argmax(sims))
            medoid_record = eval_records[c_sub_indices[best_sub_idx]]
            rec_id = getattr(medoid_record, "id", str(getattr(medoid_record, "line_number", "")))

            levels = [eval_records[i].level for i in c_sub_indices]
            services = [eval_records[i].service for i in c_sub_indices]
            dominant_level = max(set(levels), key=levels.count) if levels else "INFO"
            dominant_service = max(set(services), key=services.count) if services else "unknown"

            cluster_name = generate_descriptive_cluster_name(
                cluster_id=int(cid),
                dominant_service=dominant_service,
                top_terms=top_terms,
                representative_template=getattr(medoid_record, "template", "") or medoid_record.message[:100],
                dominant_level=dominant_level
            )

            cluster_summaries.append({
                "cluster_id": int(cid),
                "name": cluster_name,
                "size": cluster_size,
                "percentage": pct,
                "representative_template": getattr(medoid_record, "template", "") or medoid_record.message[:100],
                "top_terms": top_terms,
                "sample_log_id": rec_id,
                "sample_message": medoid_record.message[:250],
                "dominant_level": dominant_level,
                "dominant_service": dominant_service
            })

        return {
            "algorithm": "dbscan",
            "labels": full_labels,
            "assignment_statuses": full_statuses,
            "is_approximate_flags": is_approx,
            "n_clusters": n_clusters,
            "evaluated_samples": evaluated_count,
            "total_samples": n_samples,
            "sampling_ratio": round(evaluated_count / n_samples, 4),
            "is_approximate": is_sampled and self.approximate_assignment,
            "mode": "exact" if not is_sampled else ("approximate_knn" if self.approximate_assignment else "sampled_strict"),
            "noise_count": true_noise_count,
            "noise_percentage": noise_percentage,
            "core_sample_count": n_core,
            "execution_time_ms": round(duration_ms, 2),
            "silhouette_score": eval_metrics.get("silhouette_score"),
            "davies_bouldin_index": eval_metrics.get("davies_bouldin_index"),
            "calinski_harabasz_index": eval_metrics.get("calinski_harabasz_index"),
            "metrics_notes": "; ".join(eval_metrics.get("notes", [])),
            "cluster_summaries": cluster_summaries
        }

    @staticmethod
    def compute_k_distance_curve(X: sp.csr_matrix, k: int = 4, sample_size: int = 1000) -> Dict[str, Any]:
        """
        Calculates sorted k-distance curve for epsilon diagnostic analysis.
        Points at the sharpest change of curvature (knee/elbow) indicate optimal epsilon values.
        """
        n_samples = X.shape[0]
        if n_samples > sample_size:
            np.random.seed(42)
            indices = np.random.choice(n_samples, size=sample_size, replace=False)
            sub_X = X[indices]
        else:
            sub_X = X
            
        eff_k = min(k, max(2, sub_X.shape[0] - 1))
        nn = NearestNeighbors(n_neighbors=eff_k, metric="cosine")
        nn.fit(sub_X)
        distances, _ = nn.kneighbors(sub_X)
        
        k_distances = np.sort(distances[:, eff_k - 1])
        dists = [round(float(d), 4) for d in k_distances]
        curve = []
        step = max(1, len(k_distances) // 50)  # ~50 sample points for chart
        for i in range(0, len(k_distances), step):
            curve.append({
                "index": i,
                "distance": round(float(k_distances[i]), 4)
            })

        # Suggested epsilon: 80th percentile heuristic
        suggested = round(float(np.percentile(k_distances, 80)), 4) if len(k_distances) > 0 else 0.35

        return {
            "k": eff_k,
            "distances": dists,
            "suggested_eps": suggested,
            "points": curve
        }
