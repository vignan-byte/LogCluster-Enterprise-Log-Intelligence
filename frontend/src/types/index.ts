export interface Dataset {
  id: string;
  name: string;
  original_filename: string;
  file_size_bytes: number;
  format_type: string;
  total_lines: number;
  parsed_count: number;
  malformed_count: number;
  duplicate_count: number;
  status: 'PENDING' | 'PARSING' | 'READY' | 'ERROR';
  error_message?: string;
  created_at: string;
  updated_at: string;
}

export interface DatasetStats {
  dataset_id: string;
  total_logs: number;
  level_counts: Record<string, number>;
  service_counts: Record<string, number>;
  source_counts: Record<string, number>;
  cluster_count: number;
  anomaly_count: number;
  anomaly_percentage: number;
  earliest_timestamp?: string;
  latest_timestamp?: string;
}

export interface LogRecord {
  id: string;
  dataset_id: string;
  line_number: number;
  raw_text: string;
  cleaned_text: string;
  template?: string;
  timestamp?: string;
  timestamp_str?: string;
  level: string;
  source: string;
  service: string;
  message: string;
  is_duplicate: boolean;
  cluster_id?: number;
  cluster_algorithm?: string;
  anomaly_score?: number;
  is_anomaly: boolean;
  anomaly_algorithm?: string;
  outlier_type?: string;
  coord_x?: number;
  coord_y?: number;
}

export interface PaginatedLogs {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  items: LogRecord[];
}

export interface ClusterSummary {
  cluster_id: number;
  name: string;
  size: number;
  percentage: number;
  representative_template: string;
  top_terms: string[];
  sample_log_id?: string;
  sample_message?: string;
  dominant_level: string;
  dominant_service: string;
  is_true_medoid?: boolean;
}

export interface ClusteringResult {
  dataset_id: string;
  experiment_id?: string;
  algorithm: string;
  n_clusters: number;
  evaluated_samples?: number;
  total_samples?: number;
  sampling_ratio?: number;
  is_approximate?: boolean;
  noise_count: number;
  noise_percentage: number;
  silhouette_score?: number;
  davies_bouldin_index?: number;
  calinski_harabasz_index?: number;
  stability_score?: number;
  execution_time_ms: number;
  cluster_summaries: ClusterSummary[];
  metrics_notes?: string;
  dendrogram?: any;
}

export interface AnomalyEvent {
  id: string;
  line_number: number;
  timestamp?: string;
  level: string;
  service: string;
  source: string;
  message: string;
  template: string;
  anomaly_score: number;
  outlier_type: string;
  cluster_id?: number;
  explanation: string;
}

export interface AnomalyDetectionResult {
  dataset_id: string;
  experiment_id?: string;
  algorithm: string;
  total_events: number;
  anomalies_detected: number;
  anomaly_percentage: number;
  score_threshold: number;
  execution_time_ms: number;
  top_anomalies: AnomalyEvent[];
  severity_breakdown: Record<string, number>;
  service_breakdown: Record<string, number>;
}

export interface VisualizationPoint {
  id: string;
  line_number: number;
  x: number;
  y: number;
  cluster_id?: number;
  is_anomaly: boolean;
  anomaly_score?: number;
  level: string;
  service: string;
  message_preview: string;
  timestamp?: string;
}

export interface VisualizationResult {
  dataset_id: string;
  experiment_id?: string;
  method: string;
  total_points: number;
  explained_variance_ratio?: number[];
  total_variance_explained?: number;
  execution_time_ms: number;
  points: VisualizationPoint[];
  method_note: string;
}

export interface ExperimentItem {
  experiment_id: string;
  algorithm: string;
  task_type: string;
  parameters: Record<string, any>;
  metrics: Record<string, any>;
  execution_time_ms: number;
  sample_size: number;
  evaluated_samples?: number;
  is_approximate?: boolean;
  is_active?: boolean;
  created_at: string;
}

export interface ComparisonMatrix {
  dataset_id: string;
  experiments: ExperimentItem[];
}

export interface ExperimentRecord {
  id: string;
  dataset_id: string;
  task_type: string;
  algorithm: string;
  parameters: string;
  metrics?: string;
  execution_time_ms: number;
  sample_size: number;
  evaluated_samples?: number;
  is_approximate?: boolean;
  sampling_ratio?: number;
  feature_type?: string;
  is_active?: boolean;
  status: string;
  summary_text?: string;
  created_at: string;
}

export interface TemplatePattern {
  template: string;
  count: number;
  percentage: number;
  dominant_service: string;
  dominant_level: string;
  has_anomaly: boolean;
  sample_log_id?: string;
  first_seen?: string;
  last_seen?: string;
}

export interface PatternAnalysis {
  total_templates: number;
  total_logs: number;
  frequent_templates: TemplatePattern[];
  rare_templates: TemplatePattern[];
}

export interface IncidentCandidate {
  id: string;
  dataset_id: string;
  experiment_id?: string;
  title: string;
  severity: string;
  service: string;
  event_count: number;
  event_ids: string[];
  trigger_reason: string;
  first_timestamp?: string;
  last_timestamp?: string;
  status: string;
  created_at: string;
}

export interface InvestigationNote {
  id: string;
  dataset_id: string;
  experiment_id?: string;
  log_record_id?: string;
  cluster_id?: number;
  title: string;
  notes: string;
  review_status: 'UNREVIEWED' | 'INVESTIGATING' | 'CONFIRMED_ANOMALY' | 'BENIGN_FALSE_POSITIVE' | 'RESOLVED';
  author: string;
  created_at: string;
  updated_at: string;
}

export interface ElbowPoint {
  k: number;
  inertia: number;
  silhouette?: number;
}

export interface ElbowCurve {
  dataset_id: string;
  points: ElbowPoint[];
  optimal_k?: number;
  execution_time_ms: number;
}

export interface KDistanceCurve {
  dataset_id: string;
  k: number;
  distances: number[];
  suggested_eps: number;
  execution_time_ms: number;
}
