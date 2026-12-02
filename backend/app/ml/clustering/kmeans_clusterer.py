import time
import numpy as np
import scipy.sparse as sp
from sklearn.cluster import KMeans, MiniBatchKMeans
from sklearn.metrics import adjusted_rand_score
from typing import List, Dict, Any, Tuple, Optional
from app.ml.evaluation.metrics import ClusteringMetricsEvaluator
from app.ml.clustering.cluster_namer import generate_descriptive_cluster_name

class KMeansClusterer:
    def __init__(
        self,
        n_clusters: int = 5,
        random_state: int = 42,
        use_minibatch: bool = False,
        batch_size: int = 1024,
        n_init: int = 10
    ):
        self.n_clusters = n_clusters
        self.random_state = random_state
        self.use_minibatch = use_minibatch
        self.batch_size = batch_size
        self.n_init = n_init

        if self.use_minibatch:
            self.model = MiniBatchKMeans(
                n_clusters=self.n_clusters,
                init="k-means++",
                batch_size=self.batch_size,
                random_state=self.random_state,
                n_init=self.n_init
            )
        else:
            self.model = KMeans(
                n_clusters=self.n_clusters,
                init="k-means++",
                n_init=self.n_init,
                max_iter=300,
                random_state=self.random_state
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

        # Determine number of distinct sparse feature vectors to prevent ConvergenceWarning
        n_unique = n_samples
        if sp.issparse(X) and n_samples <= 10000:
            unique_sigs = set()
            for i in range(n_samples):
                row = X.getrow(i)
                unique_sigs.add((tuple(row.indices.tolist()), tuple(np.round(row.data, 6).tolist())))
            n_unique = len(unique_sigs)

        effective_k = max(1, min(self.n_clusters, n_samples, n_unique))
        notes_extra: List[str] = []
        if effective_k < self.n_clusters:
            notes_extra.append(
                f"Adjusted n_clusters from {self.n_clusters} to {effective_k} "
                f"({n_unique} distinct feature patterns across {n_samples} records)."
            )

        if effective_k == 1:
            labels = np.zeros(n_samples, dtype=int)
            centroids = np.asarray(X.mean(axis=0))
            inertia_val = 0.0
            n_iter_val = 0
            duration_ms = (time.time() - start_time) * 1000.0
        else:
            if effective_k != self.n_clusters:
                if self.use_minibatch:
                    self.model = MiniBatchKMeans(
                        n_clusters=effective_k,
                        init="k-means++",
                        batch_size=min(self.batch_size, n_samples),
                        random_state=self.random_state,
                        n_init=self.n_init,
                    )
                else:
                    self.model = KMeans(
                        n_clusters=effective_k,
                        init="k-means++",
                        n_init=self.n_init,
                        max_iter=300,
                        random_state=self.random_state,
                    )

            labels = self.model.fit_predict(X)
            centroids = self.model.cluster_centers_
            inertia_val = round(float(self.model.inertia_), 4)
            n_iter_val = int(getattr(self.model, "n_iter_", 0))
            duration_ms = (time.time() - start_time) * 1000.0

        eval_metrics = ClusteringMetricsEvaluator.evaluate(X, labels, metric="cosine")
        cluster_summaries = []

        for k in range(effective_k):
            k_mask = (labels == k)
            k_indices = np.where(k_mask)[0]
            cluster_size = len(k_indices)
            pct = round((cluster_size / n_samples * 100), 2) if n_samples > 0 else 0.0

            if cluster_size == 0:
                continue

            centroid = centroids[k]
            top_term_indices = np.argsort(centroid)[::-1][:6]
            top_terms = [feature_names[i] for i in top_term_indices if i < len(feature_names)]

            X_k = X[k_indices]
            if sp.issparse(X_k):
                c_norm = np.linalg.norm(centroid) or 1.0
                sims = (X_k.dot(centroid)) / c_norm
                best_sub_idx = int(np.argmax(sims))
            else:
                dists = np.linalg.norm(X_k - centroid, axis=1)
                best_sub_idx = int(np.argmin(dists))

            medoid_idx = k_indices[best_sub_idx]
            medoid_record = log_records[medoid_idx]
            rec_id = getattr(medoid_record, "id", str(getattr(medoid_record, "line_number", "")))

            levels = [log_records[i].level for i in k_indices]
            services = [log_records[i].service for i in k_indices]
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
            "algorithm": "minibatch_kmeans" if self.use_minibatch else "kmeans",
            "labels": labels.tolist(),
            "assignment_statuses": ["ASSIGNED"] * n_samples,
            "n_clusters": effective_k,
            "evaluated_samples": n_samples,
            "total_samples": n_samples,
            "sampling_ratio": 1.0,
            "is_approximate": self.use_minibatch,
            "noise_count": 0,
            "noise_percentage": 0.0,
            "inertia": inertia_val,
            "iterations": n_iter_val,
            "execution_time_ms": round(duration_ms, 2),
            "silhouette_score": eval_metrics.get("silhouette_score"),
            "davies_bouldin_index": eval_metrics.get("davies_bouldin_index"),
            "calinski_harabasz_index": eval_metrics.get("calinski_harabasz_index"),
            "metrics_notes": "; ".join(notes_extra + eval_metrics.get("notes", [])),
            "cluster_summaries": cluster_summaries
        }

    @staticmethod
    def compute_elbow_curve(X: sp.csr_matrix, k_min: int = 2, k_max: int = 8) -> List[Dict[str, Any]]:
        """
        Computes inertia and silhouette scores across a range of k values to determine the optimal elbow point.
        """
        n_samples = X.shape[0]
        eff_k_max = min(k_max, max(k_min, n_samples - 1))
        results = []

        for k in range(k_min, eff_k_max + 1):
            km = KMeans(n_clusters=k, init="k-means++", n_init=5, random_state=42)
            lbls = km.fit_predict(X)
            metrics = ClusteringMetricsEvaluator.evaluate(X, lbls, metric="cosine")
            results.append({
                "k": k,
                "inertia": round(float(km.inertia_), 2),
                "silhouette": metrics.get("silhouette_score")
            })

        return results

    @staticmethod
    def evaluate_cluster_stability(X: sp.csr_matrix, n_clusters: int = 5, n_runs: int = 5) -> Dict[str, Any]:
        """
        Measures cluster stability across different random seeds using Adjusted Rand Index (ARI).
        Scores close to 1.0 indicate high partition stability.
        Subsamples cleanly to 1,500 rows to bound memory usage.
        """
        eval_X = X
        if X.shape[0] > 1500:
            rng = np.random.RandomState(42)
            idx = rng.choice(X.shape[0], size=1500, replace=False)
            eval_X = X[idx]

        runs_labels = []
        eff_k = min(n_clusters, max(1, eval_X.shape[0] - 1))
        for seed in range(42, 42 + n_runs):
            km = KMeans(n_clusters=eff_k, init="k-means++", n_init=3, random_state=seed)
            runs_labels.append(km.fit_predict(eval_X))

        # Compute pairwise ARI
        pairwise_ari = []
        for i in range(n_runs):
            for j in range(i + 1, n_runs):
                ari = float(adjusted_rand_score(runs_labels[i], runs_labels[j]))
                pairwise_ari.append(ari)

        mean_ari = round(float(np.mean(pairwise_ari)), 4) if pairwise_ari else 1.0
        std_ari = round(float(np.std(pairwise_ari)), 4) if pairwise_ari else 0.0

        return {
            "mean_stability_score": mean_ari,
            "std_deviation": std_ari,
            "number_of_runs": n_runs,
            "metric": "adjusted_rand_index",
            "interpretation": "High stability" if mean_ari >= 0.8 else ("Moderate stability" if mean_ari >= 0.5 else "Low stability (sensitive to initialization)")
        }
