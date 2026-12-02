import time
import numpy as np
import scipy.sparse as sp
from sklearn.decomposition import TruncatedSVD, PCA
from sklearn.manifold import TSNE
from typing import List, Dict, Any, Optional

class DimensionalityReducer:
    @staticmethod
    def reduce_svd(
        X: sp.csr_matrix,
        log_records: List[Any],
        sample_limit: int = 5000,
        random_state: int = 42
    ) -> Dict[str, Any]:
        """
        TruncatedSVD (uncentered SVD for sparse matrices) projects TF-IDF vectors
        into 2D space while preserving vector sparsity and computational efficiency.
        Note: Unlike centered PCA, TruncatedSVD does not subtract feature means,
        which preserves matrix sparsity.
        """
        start_time = time.time()
        n_samples, n_features = X.shape
        if n_samples < 2:
            raise ValueError("Need at least 2 log records for 2D projection.")

        if n_features < 2:
            # Handle ultra-sparse / 1-token edge case gracefully
            dense_1d = X.toarray() if sp.issparse(X) else np.asarray(X)
            coords = np.column_stack([dense_1d[:, 0], np.zeros(n_samples, dtype=float)])
            explained_var = [1.0, 0.0]
            total_var = 1.0
            duration_ms = (time.time() - start_time) * 1000.0
        else:
            svd = TruncatedSVD(n_components=2, random_state=random_state)
            coords = svd.fit_transform(X)
            duration_ms = (time.time() - start_time) * 1000.0

            explained_var = [round(float(v), 4) for v in svd.explained_variance_ratio_]
            total_var = round(float(sum(explained_var)), 4)

        if n_samples > sample_limit:
            np.random.seed(random_state)
            is_anom = np.array([bool(getattr(r, "is_anomaly", False)) for r in log_records])
            anom_indices = np.where(is_anom)[0]
            norm_indices = np.where(~is_anom)[0]

            anom_sample = anom_indices[:min(len(anom_indices), sample_limit // 2)]
            remaining = sample_limit - len(anom_sample)
            norm_sample = np.random.choice(norm_indices, size=min(len(norm_indices), remaining), replace=False) if len(norm_indices) > 0 else np.array([], dtype=int)
            chosen_indices = np.sort(np.concatenate([anom_sample, norm_sample]))
        else:
            chosen_indices = np.arange(n_samples)

        points = []
        for i in chosen_indices:
            rec = log_records[i]
            rec_id = getattr(rec, "id", str(getattr(rec, "line_number", "")))
            points.append({
                "id": rec_id,
                "line_number": rec.line_number,
                "x": round(float(coords[i, 0]), 4),
                "y": round(float(coords[i, 1]), 4),
                "cluster_id": getattr(rec, "cluster_id", None),
                "is_anomaly": getattr(rec, "is_anomaly", False),
                "anomaly_score": getattr(rec, "anomaly_score", None),
                "level": rec.level,
                "service": rec.service,
                "message_preview": rec.message[:80],
                "timestamp": getattr(rec, "timestamp", None)
            })

        return {
            "method": "svd",
            "total_points": len(points),
            "total_samples": n_samples,
            "evaluated_samples": len(points),
            "explained_variance_ratio": explained_var,
            "total_variance_explained": total_var,
            "execution_time_ms": round(duration_ms, 2),
            "points": points,
            "method_note": "TruncatedSVD performs uncentered SVD directly on sparse matrices, avoiding high-memory dense conversion while reporting explained variance."
        }

    @staticmethod
    def reduce_pca_centered(
        X: sp.csr_matrix,
        log_records: List[Any],
        max_samples: int = 2500,
        random_state: int = 42
    ) -> Dict[str, Any]:
        """
        Standard centered PCA. Because mean-centering destroys matrix sparsity,
        this is executed on a bounded representative sample.
        """
        start_time = time.time()
        n_samples, n_features = X.shape
        if n_samples < 2:
            raise ValueError("Need at least 2 log records for PCA 2D projection.")

        effective_max = min(int(max_samples), 2000)
        if n_samples > effective_max:
            rng = np.random.RandomState(random_state)
            indices = rng.choice(n_samples, size=effective_max, replace=False)
            sub_X = X[indices]
            sub_records = [log_records[i] for i in indices]
        else:
            sub_X = X
            sub_records = log_records

        sub_dense = (
            sub_X.toarray().astype(np.float32, copy=False)
            if sp.issparse(sub_X)
            else np.asarray(sub_X, dtype=np.float32)
        )
        if n_features < 2:
            coords = np.column_stack([sub_dense[:, 0], np.zeros(sub_dense.shape[0], dtype=np.float32)])
            explained_var = [1.0, 0.0]
            total_var = 1.0
            duration_ms = (time.time() - start_time) * 1000.0
        else:
            pca = PCA(n_components=2, random_state=random_state)
            coords = pca.fit_transform(sub_dense)
            duration_ms = (time.time() - start_time) * 1000.0

            explained_var = [round(float(v), 4) for v in pca.explained_variance_ratio_]
            total_var = round(float(sum(explained_var)), 4)
        del sub_dense

        points = []
        for i, rec in enumerate(sub_records):
            rec_id = getattr(rec, "id", str(getattr(rec, "line_number", "")))
            points.append({
                "id": rec_id,
                "line_number": rec.line_number,
                "x": round(float(coords[i, 0]), 4),
                "y": round(float(coords[i, 1]), 4),
                "cluster_id": getattr(rec, "cluster_id", None),
                "is_anomaly": getattr(rec, "is_anomaly", False),
                "anomaly_score": getattr(rec, "anomaly_score", None),
                "level": rec.level,
                "service": rec.service,
                "message_preview": rec.message[:80],
                "timestamp": getattr(rec, "timestamp", None)
            })

        return {
            "method": "pca",
            "total_points": len(points),
            "explained_variance_ratio": explained_var,
            "total_variance_explained": total_var,
            "execution_time_ms": round(duration_ms, 2),
            "points": points,
            "method_note": "Standard PCA with mean centering computed on dense sample. Features are centered around origin to capture maximum orthogonal variance."
        }

    @staticmethod
    def reduce_tsne(
        X: sp.csr_matrix,
        log_records: List[Any],
        perplexity: float = 30.0,
        sample_limit: int = 2000,
        random_state: int = 42
    ) -> Dict[str, Any]:
        start_time = time.time()
        n_samples = X.shape[0]

        effective_max = min(int(sample_limit), 1500)
        if n_samples > effective_max:
            rng = np.random.RandomState(random_state)
            indices = rng.choice(n_samples, size=effective_max, replace=False)
            sub_X = X[indices]
            sub_records = [log_records[i] for i in indices]
        else:
            sub_X = X
            sub_records = log_records

        eff_samples = sub_X.shape[0]
        eff_perplexity = min(perplexity, max(5.0, (eff_samples - 1) / 3.0))
        sub_X_dense = (
            sub_X.toarray().astype(np.float32, copy=False)
            if sp.issparse(sub_X)
            else np.asarray(sub_X, dtype=np.float32)
        )

        tsne = TSNE(
            n_components=2,
            perplexity=eff_perplexity,
            metric="cosine",
            random_state=random_state,
            init="random",
            learning_rate="auto",
            n_jobs=-1
        )
        coords = tsne.fit_transform(sub_X_dense)
        duration_ms = (time.time() - start_time) * 1000.0

        points = []
        for i, rec in enumerate(sub_records):
            rec_id = getattr(rec, "id", str(getattr(rec, "line_number", "")))
            points.append({
                "id": rec_id,
                "line_number": rec.line_number,
                "x": round(float(coords[i, 0]), 4),
                "y": round(float(coords[i, 1]), 4),
                "cluster_id": getattr(rec, "cluster_id", None),
                "is_anomaly": getattr(rec, "is_anomaly", False),
                "anomaly_score": getattr(rec, "anomaly_score", None),
                "level": rec.level,
                "service": rec.service,
                "message_preview": rec.message[:80],
                "timestamp": getattr(rec, "timestamp", None)
            })

        return {
            "method": "tsne",
            "total_points": len(points),
            "explained_variance_ratio": None,
            "total_variance_explained": None,
            "execution_time_ms": round(duration_ms, 2),
            "points": points,
            "method_note": f"t-SNE non-linear manifold projection using cosine metric (perplexity={round(eff_perplexity, 1)}). Preserves local neighborhood topology."
        }

    @staticmethod
    def reduce_umap(
        X: sp.csr_matrix,
        log_records: List[Any],
        sample_limit: int = 2000,
        random_state: int = 42
    ) -> Dict[str, Any]:
        """
        Attempts UMAP reduction if umap-learn is available, otherwise falls back to t-SNE.
        """
        try:
            import umap
        except ImportError:
            raise ValueError(
                "The 'umap-learn' package is required for UMAP dimensionality reduction but is not installed in the current environment. "
                "Please install it using 'pip install umap-learn' or choose SVD, PCA, or t-SNE."
            )

        start_time = time.time()
        n_samples = X.shape[0]
        if n_samples > sample_limit:
            np.random.seed(random_state)
            indices = np.random.choice(n_samples, size=sample_limit, replace=False)
            sub_X = X[indices]
            sub_records = [log_records[i] for i in indices]
        else:
            sub_X = X
            sub_records = log_records

        reducer = umap.UMAP(n_components=2, metric="cosine", random_state=random_state)
        coords = reducer.fit_transform(sub_X)
        duration_ms = (time.time() - start_time) * 1000.0

        points = []
        for i, rec in enumerate(sub_records):
            rec_id = getattr(rec, "id", str(getattr(rec, "line_number", "")))
            points.append({
                "id": rec_id,
                "line_number": rec.line_number,
                "x": round(float(coords[i, 0]), 4),
                "y": round(float(coords[i, 1]), 4),
                "cluster_id": getattr(rec, "cluster_id", None),
                "is_anomaly": getattr(rec, "is_anomaly", False),
                "anomaly_score": getattr(rec, "anomaly_score", None),
                "level": rec.level,
                "service": rec.service,
                "message_preview": rec.message[:80],
                "timestamp": getattr(rec, "timestamp", None)
            })

        return {
            "method": "umap",
            "total_points": len(points),
            "explained_variance_ratio": None,
            "total_variance_explained": None,
            "execution_time_ms": round(duration_ms, 2),
            "points": points,
            "method_note": "UMAP fuzzy simplicial set projection preserving both global and local manifold structure."
        }
