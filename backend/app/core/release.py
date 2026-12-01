"""
LogCluster V6.2.0 — Authoritative Centralized Release Manifest
Single source of truth for release identities across Frontend, Backend, ML Engine,
Database Schema, and Worker Architecture.
"""
import importlib.util
import os
import subprocess
from pathlib import Path
from typing import Dict, Any
from app.core.config import settings


def is_umap_available() -> bool:
    return importlib.util.find_spec("umap") is not None


def _resolve_git_commit() -> str:
    env_commit = os.getenv("RENDER_GIT_COMMIT") or os.getenv("GIT_COMMIT")
    if env_commit:
        return env_commit[:12]
    try:
        repo_root = Path(__file__).resolve().parents[3]
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(repo_root),
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2,
        ).strip()
        if out:
            return out
    except Exception:
        pass
    return "unknown"


_BASE_CAPABILITIES = [
    "unsupervised_clustering",
    "k_means",
    "minibatch_kmeans",
    "k_medoids",
    "dbscan",
    "hierarchical_agglomerative",
    "anomaly_detection",
    "isolation_forest",
    "local_outlier_factor",
    "dimensionality_reduction",
    "truncated_svd",
    "pca",
    "t_sne",
    "association_rule_mining",
    "nexus_commerce_storefront",
    "nexus_telemetry_simulator",
    "incident_correlation_studio",
    "closed_loop_recovery_verification",
    "incident_replay_studio",
    "unknown_log_pattern_taxonomy",
    "external_application_ingestion",
    "durable_background_jobs",
    "hosted_worker_mode",
    "dynamic_system_diagnostics",
    "jwt_rbac_authentication",
]


RELEASE_MANIFEST: Dict[str, Any] = {
    "application_name": "LogCluster",
    "application_tagline": "Observe. Detect. Understand. Investigate. Verify.",
    "release_version": "6.2.0",
    "release_name": "LogCluster V6.2.0 Complete Functional & Enterprise Hardening Release",
    "release_channel": "stable",
    "build_id": "LC-V6.2-HARDENED-20261202",
    "build_timestamp": "2026-12-01T23:55:00Z",
    "api_contract_version": "v1",
    "backend_version": "6.2.0",
    "frontend_version": "6.2.0",
    "ml_engine_version": "6.2.0",
    "worker_version": "6.2.0",
    "database_schema_revision": "0006_v62_security_and_isolation",
    "supported_capabilities": _BASE_CAPABILITIES,
    "compatibility": {
        "min_python_version": "3.10.0",
        "min_node_version": "20.19.0",
        "supported_os": ["Windows", "Linux", "macOS"],
        "max_ingest_batch_size": 500,
        "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_BYTES // (1024 * 1024),
    },
}


def get_release_manifest() -> Dict[str, Any]:
    """Returns the release manifest with dynamically resolved Git commit and runtime capabilities."""
    manifest = dict(RELEASE_MANIFEST)
    manifest["git_commit"] = _resolve_git_commit()
    umap_ok = is_umap_available()
    caps = list(_BASE_CAPABILITIES)
    if umap_ok:
        caps.append("umap")
    manifest["supported_capabilities"] = caps
    manifest["capability_flags"] = {
        "umap_available": umap_ok,
        "umap_reason": (
            "Available"
            if umap_ok
            else "Disabled on Render Free: 'umap-learn'/'numba' exceeds 512 MB runtime memory ceiling. Use SVD, PCA, or t-SNE."
        ),
        "auth_enforced": True,
        "demo_mode": bool(settings.LOGCLUSTER_DEMO_MODE),
    }
    manifest["compatibility"] = {
        **RELEASE_MANIFEST["compatibility"],
        "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_BYTES // (1024 * 1024),
    }
    return manifest
