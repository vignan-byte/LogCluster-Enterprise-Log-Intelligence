"""
LogCluster V6.1.0 — Authoritative Centralized Release Manifest
Single source of truth for release identities across Frontend, Backend, ML Engine,
Database Schema, and Worker Architecture.
"""
import os
import subprocess
from pathlib import Path
from typing import Dict, Any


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


RELEASE_MANIFEST: Dict[str, Any] = {
    "application_name": "LogCluster",
    "application_tagline": "Observe. Detect. Understand. Investigate. Verify.",
    "release_version": "6.1.0",
    "release_name": "LogCluster V6.1.0 Production Reliability Release",
    "release_channel": "stable",
    "build_id": "LC-V6.1-RELIABILITY-20261201",
    "build_timestamp": "2026-12-01T10:30:00Z",
    "api_contract_version": "v1",
    "backend_version": "6.1.0",
    "frontend_version": "6.1.0",
    "ml_engine_version": "6.1.0",
    "worker_version": "6.1.0",
    "database_schema_revision": "0005_v6_reliability_and_isolation",
    "supported_capabilities": [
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
        "umap",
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
    ],
    "compatibility": {
        "min_python_version": "3.10.0",
        "min_node_version": "18.0.0",
        "supported_os": ["Windows", "Linux", "macOS"],
        "max_ingest_batch_size": 500,
        "max_upload_size_mb": 50,
    },
}


def get_release_manifest() -> Dict[str, Any]:
    """Returns the release manifest with dynamically resolved Git commit."""
    manifest = dict(RELEASE_MANIFEST)
    manifest["git_commit"] = _resolve_git_commit()
    return manifest
