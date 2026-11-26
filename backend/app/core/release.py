"""
LogCluster V6.0.0 — Authoritative Centralized Release Manifest
Phase 34.2 Compliance: Single source of truth for release identities across
Frontend, Backend, ML Engine, Database Schema, and Worker Architecture.
"""
from typing import Dict, Any, List

RELEASE_MANIFEST: Dict[str, Any] = {
    "application_name": "LogCluster",
    "application_tagline": "Observe. Detect. Understand. Investigate. Verify.",
    "release_version": "6.0.0",
    "release_name": "LogCluster V6.0.0 Final Verified Enterprise Release",
    "release_channel": "stable",
    "build_id": "LC-V6-RELEASE-20261127",
    "build_timestamp": "2026-11-27T02:30:00Z",
    "git_commit": "1e9fce2",
    "api_contract_version": "v1",
    "backend_version": "6.0.0",
    "frontend_version": "6.0.0",
    "ml_engine_version": "6.0.0",
    "worker_version": "6.0.0",
    "database_schema_revision": "0005_v6_baseline_isolation",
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
        "dynamic_system_diagnostics"
    ],
    "compatibility": {
        "min_python_version": "3.10.0",
        "min_node_version": "18.0.0",
        "supported_os": ["Windows", "Linux", "macOS"],
        "max_ingest_batch_size": 500,
        "max_upload_size_mb": 50
    }
}


def get_release_manifest() -> Dict[str, Any]:
    """Returns the immutable release manifest."""
    return RELEASE_MANIFEST
