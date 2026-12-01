/**
 * LogCluster V6.1.0 — Authoritative Centralized Frontend Release Manifest
 * Single source of truth for UI versioning and API contract synchronization.
 */

export interface ReleaseManifest {
  applicationName: string;
  applicationTagline: string;
  releaseVersion: string;
  releaseName: string;
  buildId: string;
  buildTimestamp: string;
  apiContractVersion: string;
  backendExpectedVersion: string;
  mlEngineVersion: string;
  databaseSchemaRevision: string;
  supportedCapabilities: string[];
}

export const RELEASE_MANIFEST: ReleaseManifest = {
  applicationName: 'LogCluster',
  applicationTagline: 'Observe. Detect. Understand. Investigate. Verify.',
  releaseVersion: '6.2.0',
  releaseName: 'LogCluster V6.2.0 Complete Functional & Enterprise Hardening Release',
  buildId: 'LC-V6.2-HARDENED-20261202',
  buildTimestamp: '2026-12-02T00:00:00Z',
  apiContractVersion: 'v1',
  backendExpectedVersion: '6.2.0',
  mlEngineVersion: '6.2.0',
  databaseSchemaRevision: '0006_v62_security_and_isolation',
  supportedCapabilities: [
    'unsupervised_clustering',
    'anomaly_detection',
    'dimensionality_reduction',
    'association_rule_mining',
    'nexus_commerce_storefront',
    'nexus_telemetry_simulator',
    'incident_correlation_studio',
    'closed_loop_recovery_verification',
    'incident_replay_studio',
    'unknown_log_pattern_taxonomy',
    'external_application_ingestion',
    'durable_background_jobs',
    'hosted_worker_mode',
    'dynamic_system_diagnostics',
    'rbac_jwt_csrf_security',
    'dataset_tenant_isolation',
    'global_search_and_notifications'
  ]
};
