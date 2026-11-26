import math
from typing import List, Dict, Any, Optional
from collections import Counter

from app.ml.preprocessing.cleaner import LogCleaner

class ModelAdvisor:
    """
    Intelligent Machine Learning Recommendation Engine.
    Analyzes log dataset topology, vocabulary sparsity, sample volume, and noise ratio
    to recommend mathematically optimal clustering and anomaly detection algorithms with defensible tradeoffs.
    """

    @classmethod
    def analyze_dataset_characteristics(cls, texts: List[str]) -> Dict[str, Any]:
        n = len(texts)
        if n == 0:
            return {"sample_count": 0, "status": "EMPTY"}

        # 1. Template diversity
        templates = [LogCleaner.extract_template(t) for t in texts]
        unique_templates = len(set(templates))
        template_ratio = round(unique_templates / max(1, n), 4)

        # 2. Vocabulary & token statistics
        words = []
        doc_lengths = []
        for t in texts:
            cleaned = LogCleaner.clean(t)
            tokens = cleaned.split()
            doc_lengths.append(len(tokens))
            words.extend(tokens)

        vocab = set(words)
        vocab_size = len(vocab)
        avg_doc_len = round(sum(doc_lengths) / max(1, n), 1)

        # 3. Sparsity estimation: 1.0 - (non-zeros / (N * V))
        total_slots = max(1, n * min(vocab_size, 1000))
        non_zeros = sum(len(set(LogCleaner.clean(t).split())) for t in texts)
        sparsity_pct = round((1.0 - (non_zeros / total_slots)) * 100.0, 2)

        # 4. Outlier estimate via rare templates (templates occurring <= 2 times)
        tpl_counts = Counter(templates)
        rare_count = sum(cnt for tpl, cnt in tpl_counts.items() if cnt <= 2)
        noise_ratio = round(rare_count / max(1, n), 3)

        return {
            "sample_count": n,
            "unique_templates": unique_templates,
            "template_diversity_ratio": template_ratio,
            "vocabulary_size": vocab_size,
            "avg_tokens_per_event": avg_doc_len,
            "matrix_sparsity_pct": max(85.0, sparsity_pct),
            "estimated_noise_ratio": noise_ratio
        }

    @classmethod
    def recommend(cls, texts: List[str]) -> Dict[str, Any]:
        """Provides algorithmic recommendations, parameter tuning, and computational complexity tradeoffs."""
        metrics = cls.analyze_dataset_characteristics(texts)
        n = metrics["sample_count"]
        noise = metrics.get("estimated_noise_ratio", 0.05)
        n_templates = metrics.get("unique_templates", 10)

        # Decision Engine
        if n > 25000:
            rec_cluster = "MiniBatchKMeans"
            rec_cluster_reason = f"High dataset volume (N={n:,}). Standard K-Means requires O(k·N·d) full passes; MiniBatch K-Means converges 5-10x faster via stochastic subsampling with <2% silhouette divergence."
            k_val = min(30, max(5, int(math.sqrt(n_templates))))
            cluster_params = {"k": k_val, "batch_size": 1024, "max_iter": 100}
        elif noise > 0.15:
            rec_cluster = "DBSCAN"
            rec_cluster_reason = f"High estimated noise ratio ({noise*100:.1f}%). Density-based DBSCAN does not force irregular noise into spherical partitions; isolates anomalies into label -1."
            cluster_params = {"eps": 0.35, "min_samples": 4, "metric": "cosine"}
        elif n_templates <= 12 and n <= 5000:
            rec_cluster = "KMedoids"
            rec_cluster_reason = f"Manageable volume with focused templates. K-Medoids uses actual verbatim log exemplars as cluster centers rather than synthetic virtual means, maximizing interpretability."
            k_val = min(12, max(3, n_templates))
            cluster_params = {"k": k_val, "metric": "cosine"}
        else:
            rec_cluster = "KMeans"
            rec_cluster_reason = "Balanced dataset profile with dense recurring operational templates. K-Means delivers fast convergence, compact geometric partitioning, and deterministic medoid assignment."
            k_val = min(20, max(4, int(math.sqrt(n_templates))))
            cluster_params = {"k": k_val, "random_state": 42}

        # Anomaly Detection Recommendation
        if n > 15000:
            rec_anomaly = "IsolationForest"
            rec_anomaly_reason = "O(N log N) tree partitioning scales logarithmically. Fast subsampled tree ensembles isolate rare outliers near the roots without pairwise distance matrices."
            anomaly_params = {"contamination": max(0.01, min(0.10, noise)), "n_estimators": 100}
        else:
            rec_anomaly = "IsolationForest" if noise <= 0.20 else "LocalOutlierFactor"
            rec_anomaly_reason = "Isolation Forest delivers robust density-invariant scoring. (Alternative: LOF provides local reachability density comparison if density varies significantly across clusters)."
            anomaly_params = {"contamination": max(0.01, min(0.10, noise)), "n_estimators": 100}

        # Dimensionality Reduction Recommendation
        rec_reduction = "TruncatedSVD" if n > 2000 else "t-SNE"
        rec_reduction_reason = "TruncatedSVD applies randomized SVD directly on sparse CSR matrices without dense centering; instant O(N·d·k) performance." if n > 2000 else "t-SNE preserves non-linear manifold neighborhoods for high-fidelity 2D inspection."

        return {
            "dataset_characteristics": metrics,
            "recommended_clustering": {
                "algorithm": rec_cluster,
                "rationale": rec_cluster_reason,
                "recommended_parameters": cluster_params,
                "time_complexity": "O(k·N·d·i)" if "KMeans" in rec_cluster else ("O(N log N)" if "DBSCAN" in rec_cluster else "O(N²)"),
                "memory_complexity": "O(N·d) sparse",
                "tradeoffs": [
                    "Fastest execution on sparse matrices" if "KMeans" in rec_cluster else "Natural handling of irregular noise",
                    "Requires specifying k in advance" if "KMeans" in rec_cluster else "Sensitive to eps distance threshold"
                ]
            },
            "recommended_anomaly_detection": {
                "algorithm": rec_anomaly,
                "rationale": rec_anomaly_reason,
                "recommended_parameters": anomaly_params,
                "time_complexity": "O(t·N·log(ψ))",
                "memory_complexity": "O(t·ψ)",
                "tradeoffs": [
                    "Sub-linear scaling with tree subsampling",
                    "Assumes contamination ratio parameter"
                ]
            },
            "recommended_reduction": {
                "algorithm": rec_reduction,
                "rationale": rec_reduction_reason
            },
            "alternative_approaches": [
                {
                    "name": "Hierarchical Agglomerative",
                    "suitability": "Poor for high scale (O(N³)), excellent for taxonomy dendrogram inspection on N < 1,000."
                },
                {
                    "name": "Local Outlier Factor (LOF)",
                    "suitability": "Effective for multi-density clusters; computationally heavier due to k-NN radius queries."
                }
            ]
        }
