import time
import numpy as np
import scipy.sparse as sp
from sklearn.cluster import AgglomerativeClustering
from scipy.cluster.hierarchy import linkage as scipy_linkage
from typing import List, Dict, Any, Optional
from app.ml.evaluation.metrics import ClusteringMetricsEvaluator
from app.ml.clustering.cluster_namer import generate_descriptive_cluster_name

class HierarchicalClusterer:
    def __init__(
        self,
        n_clusters: int = 5,
        linkage: str = "average",
        max_samples: int = 2500
    ):
        self.n_clusters = n_clusters
        self.linkage = linkage.lower()
        self.max_samples = max_samples

        # Strict linkage and metric compatibility validation
        if self.linkage == "ward":
            self.metric = "euclidean"
            self.linkage_note = "Ward linkage minimizes within-cluster variance and strictly requires Euclidean distance."
        elif self.linkage in ["average", "complete", "single"]:
            self.metric = "cosine"
            self.linkage_note = f"{self.linkage.capitalize()} linkage with cosine distance preserves text directional similarity."
        else:
            raise ValueError(f"Unsupported linkage criterion '{linkage}'. Supported: average, complete, single, ward.")

        self.model = AgglomerativeClustering(
            n_clusters=self.n_clusters,
            metric=self.metric,
            linkage=self.linkage
        )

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
        if n_samples < 2:
            raise ValueError("Hierarchical clustering requires at least 2 log records.")

        # CRITICAL MEMORY FIX: Enforce <=1500 ceiling and cast float32 AFTER subsampling sparse matrix
        effective_max = min(int(self.max_samples), 1500)
        is_sampled = n_samples > effective_max
        if is_sampled:
            rng = np.random.RandomState(42)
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
        if effective_k < self.n_clusters:
            self.model = AgglomerativeClustering(
                n_clusters=effective_k,
                metric=self.metric,
                linkage=self.linkage
            )

        # Convert ONLY the sampled subset to float32 dense representation
        eval_dense = (
            eval_sparse.toarray().astype(np.float32, copy=False)
            if sp.issparse(eval_sparse)
            else np.asarray(eval_sparse, dtype=np.float32)
        )

        # Fit model on evaluated sample
        sub_labels = self.model.fit_predict(eval_dense)
        duration_ms = (time.time() - start_time) * 1000.0

        # Real dendrogram generation for sample
        dendrogram_data = self._generate_dendrogram_data(eval_dense, eval_records)

        # Build full status and label tracking:
        full_labels = [None] * n_samples
        full_statuses = ["NOT_EVALUATED"] * n_samples

        for idx, orig_i in enumerate(eval_indices):
            full_labels[orig_i] = int(sub_labels[idx])
            full_statuses[orig_i] = "ASSIGNED"

        # Internal validation metrics on evaluated sample
        eval_metrics = ClusteringMetricsEvaluator.evaluate(
            eval_sparse,
            sub_labels,
            metric=self.metric
        )

        # Cluster summaries & representative medoids
        cluster_summaries = []
        for k in range(effective_k):
            k_mask = (sub_labels == k)
            k_sub_indices = np.where(k_mask)[0]
            cluster_size = len(k_sub_indices)
            pct = round((cluster_size / evaluated_count * 100), 2)

            if cluster_size == 0:
                continue

            X_k = eval_dense[k_sub_indices]
            mean_vec = X_k.mean(axis=0)
            top_term_indices = np.argsort(mean_vec)[::-1][:6]
            top_terms = [feature_names[i] for i in top_term_indices if i < len(feature_names)]

            dists = np.linalg.norm(X_k - mean_vec, axis=1)
            medoid_record = eval_records[k_sub_indices[int(np.argmin(dists))]]
            rec_id = getattr(medoid_record, "id", str(getattr(medoid_record, "line_number", "")))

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
                "dominant_service": dominant_service
            })

        return {
            "algorithm": "hierarchical",
            "labels": full_labels,
            "assignment_statuses": full_statuses,
            "n_clusters": effective_k,
            "evaluated_samples": evaluated_count,
            "total_samples": n_samples,
            "sampling_ratio": round(evaluated_count / n_samples, 4),
            "is_approximate": is_sampled,
            "noise_count": 0,
            "noise_percentage": 0.0,
            "execution_time_ms": round(duration_ms, 2),
            "linkage": self.linkage,
            "metric": self.metric,
            "linkage_note": self.linkage_note,
            "dendrogram": dendrogram_data,
            "silhouette_score": eval_metrics.get("silhouette_score"),
            "davies_bouldin_index": eval_metrics.get("davies_bouldin_index"),
            "calinski_harabasz_index": eval_metrics.get("calinski_harabasz_index"),
            "metrics_notes": "; ".join(eval_metrics.get("notes", [])),
            "cluster_summaries": cluster_summaries
        }

    def _generate_dendrogram_data(self, dense_data: np.ndarray, records: List[Any], max_nodes: int = 50) -> Dict[str, Any]:
        """
        Computes hierarchical linkage tree using scipy and generates real dendrogram nodes.
        """
        try:
            n_samples = dense_data.shape[0]
            if n_samples > max_nodes:
                # Subsample small representative set for clean visualization
                np.random.seed(42)
                d_idx = np.random.choice(n_samples, size=max_nodes, replace=False)
                d_data = dense_data[d_idx]
                labels_sample = [f"#{getattr(records[i], 'line_number', i)}" for i in d_idx]
            else:
                d_data = dense_data
                labels_sample = [f"#{getattr(r, 'line_number', i)}" for i, r in enumerate(records)]

            Z = scipy_linkage(d_data, method=self.linkage, metric=self.metric)
            
            # Format linkage matrix for frontend visualization: [cluster1, cluster2, distance, count]
            nodes = []
            for idx, row in enumerate(Z):
                nodes.append({
                    "step": idx + 1,
                    "cluster_a": int(row[0]),
                    "cluster_b": int(row[1]),
                    "distance": round(float(row[2]), 4),
                    "cluster_size": int(row[3])
                })
                
            return {
                "nodes": nodes[-20:],  # Top 20 hierarchical mergers for clear visualization
                "leaves": labels_sample[:25],
                "method": self.linkage,
                "metric": self.metric
            }
        except Exception as e:
            return {
                "nodes": [],
                "leaves": [],
                "error": str(e)
            }
