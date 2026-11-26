/**
 * LogCluster V6.0.0 — Authoritative Centralized Frontend Release Manifest
 * Phase 34.2 Compliance: Single source of truth for UI versioning and API contract synchronization.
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
  releaseVersion: '6.0.0',
  releaseName: 'LogCluster V6.0.0 Final Verified Enterprise Release',
  buildId: 'LC-V6-RELEASE-20261127',
  buildTimestamp: '2026-11-27T02:30:00Z',
  apiContractVersion: 'v1',
  backendExpectedVersion: '6.0.0',
  mlEngineVersion: '6.0.0',
  databaseSchemaRevision: '0005_v6_baseline_isolation',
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
    'dynamic_system_diagnostics'
  ]
};
