from typing import Optional, Dict, Any, Tuple
import numpy as np
import scipy.sparse as sp
from sklearn.metrics import silhouette_score, davies_bouldin_score, calinski_harabasz_score

class ClusteringMetricsEvaluator:
    @classmethod
    def evaluate(
        cls,
        X: sp.csr_matrix,
        labels: np.ndarray,
        metric: str = "cosine"
    ) -> Dict[str, Any]:
        """
        Evaluates clustering results using internal validation metrics.
        Returns calculated metrics or None with diagnostic reason.
        """
        labels = np.asarray(labels)
        n_samples = X.shape[0]
        
        # Filter out noise points (-1 in DBSCAN) for metric computation if needed
        non_noise_mask = (labels != -1)
        valid_labels = labels[non_noise_mask]
        unique_valid_clusters = np.unique(valid_labels)
        n_clusters = len(unique_valid_clusters)
        
        noise_count = int(np.sum(labels == -1))
        noise_pct = round((noise_count / n_samples * 100), 2) if n_samples > 0 else 0.0

        res: Dict[str, Any] = {
            "n_clusters": n_clusters,
            "noise_count": noise_count,
            "noise_percentage": noise_pct,
            "silhouette_score": None,
            "davies_bouldin_index": None,
            "calinski_harabasz_index": None,
            "notes": []
        }
        
        if n_clusters < 2:
            res["notes"].append("Internal validation metrics (Silhouette, Davies-Bouldin, Calinski-Harabasz) are undefined when fewer than 2 valid clusters are found.")
            return res
            
        if len(valid_labels) <= n_clusters:
            res["notes"].append("Number of non-noise samples must be greater than number of clusters to compute evaluation metrics.")
            return res
            
        # Representative sampling for full evaluation to bound pairwise O(N^2) memory safely
        eval_X = X[non_noise_mask]
        eval_labels = valid_labels

        if eval_X.shape[0] > 1500:
            rng = np.random.RandomState(42)
            sample_indices = rng.choice(eval_X.shape[0], size=1500, replace=False)
            eval_X = eval_X[sample_indices]
            eval_labels = eval_labels[sample_indices]
            res["notes"].append("Evaluation metrics computed on representative sample of 1,500 points for memory efficiency.")

        # 1. Silhouette Score (remains sparse CSR when metric='cosine')
        try:
            sil = float(silhouette_score(eval_X, eval_labels, metric=metric))
            res["silhouette_score"] = round(sil, 4)
        except Exception as e:
            res["notes"].append(f"Silhouette calculation error: {str(e)}")

        # 2. Davies-Bouldin & Calinski-Harabasz share one bounded float32 dense slice
        eval_X_dense = None
        try:
            eval_X_dense = (
                eval_X.toarray().astype(np.float32, copy=False)
                if sp.issparse(eval_X)
                else np.asarray(eval_X, dtype=np.float32)
            )
            db = float(davies_bouldin_score(eval_X_dense, eval_labels))
            res["davies_bouldin_index"] = round(db, 4)
        except Exception as e:
            res["notes"].append(f"Davies-Bouldin calculation error: {str(e)}")

        try:
            if eval_X_dense is None:
                eval_X_dense = (
                    eval_X.toarray().astype(np.float32, copy=False)
                    if sp.issparse(eval_X)
                    else np.asarray(eval_X, dtype=np.float32)
                )
            ch = float(calinski_harabasz_score(eval_X_dense, eval_labels))
            res["calinski_harabasz_index"] = round(ch, 4)
        except Exception as e:
            res["notes"].append(f"Calinski-Harabasz calculation error: {str(e)}")
        finally:
            del eval_X_dense

        return res
