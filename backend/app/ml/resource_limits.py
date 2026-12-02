"""Server-side per-algorithm resource limits enforcing safe execution inside 512 MB hosted containers."""
import os
from typing import Any, Dict

CLUSTERING_SAMPLE_LIMITS: Dict[str, int] = {
    "kmeans": 20000,
    "minibatch_kmeans": 20000,
    "dbscan": 5000,
    "kmedoids": 1500,
    "hierarchical": 1500,
}

VISUALIZATION_SAMPLE_LIMITS: Dict[str, int] = {
    "svd": 5000,
    "pca": 2000,
    "tsne": 1500,
    "umap": 1500,
}


def is_constrained_runtime() -> bool:
    return os.getenv("LOGCLUSTER_HOSTED_WORKER", "0") == "1"


def get_max_features_limit() -> int:
    return 1500 if is_constrained_runtime() else 2000


def get_max_dataset_records_for_ml() -> int:
    return 20000 if is_constrained_runtime() else 50000


def validate_clustering_request_limits(req: Any) -> int:
    """Enforces server-side caps; raises ValueError when an explicit request exceeds hard ceilings."""
    algo = str(getattr(req, "algorithm", "kmeans")).lower()
    cap = CLUSTERING_SAMPLE_LIMITS.get(algo, 5000)
    max_feat_cap = get_max_features_limit()
    explicit_fields = getattr(req, "model_fields_set", set())

    if int(getattr(req, "max_features", 1000)) > max_feat_cap:
        raise ValueError(
            f"max_features={req.max_features} exceeds server limit of {max_feat_cap}."
        )
    if "sample_limit" in explicit_fields and int(req.sample_limit) > cap:
        raise ValueError(
            f"sample_limit={req.sample_limit} exceeds maximum server limit of {cap} for {algo}."
        )
    return min(int(getattr(req, "sample_limit", cap)), cap)


def validate_anomaly_request_limits(req: Any) -> None:
    max_feat_cap = get_max_features_limit()
    if int(getattr(req, "max_features", 1000)) > max_feat_cap:
        raise ValueError(
            f"max_features={req.max_features} exceeds server limit of {max_feat_cap}."
        )


def validate_visualization_request_limits(req: Any) -> int:
    method = str(getattr(req, "method", "svd")).lower()
    cap = VISUALIZATION_SAMPLE_LIMITS.get(method, 2000)
    explicit_fields = getattr(req, "model_fields_set", set())
    if "sample_limit" in explicit_fields and int(req.sample_limit) > cap:
        raise ValueError(
            f"sample_limit={req.sample_limit} exceeds maximum server limit of {cap} for {method}."
        )
    return min(int(getattr(req, "sample_limit", cap)), cap)
