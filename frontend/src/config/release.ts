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
  releaseVersion: '6.1.0',
  releaseName: 'LogCluster V6.1.0 Production Reliability Release',
  buildId: 'LC-V6.1-RELIABILITY-20261201',
  buildTimestamp: '2026-12-01T10:30:00Z',
  apiContractVersion: 'v1',
  backendExpectedVersion: '6.1.0',
  mlEngineVersion: '6.1.0',
  databaseSchemaRevision: '0005_v6_reliability_and_isolation',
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
    'dynamic_system_diagnostics'
  ]
};
