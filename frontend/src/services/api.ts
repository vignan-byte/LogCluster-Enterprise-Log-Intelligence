import {
  Dataset,
  DatasetStats,
  PaginatedLogs,
  LogRecord,
  ClusteringResult,
  AnomalyDetectionResult,
  VisualizationResult,
  ComparisonMatrix,
  ExperimentRecord,
  PatternAnalysis,
  IncidentCandidate,
  InvestigationNote,
  ElbowCurve,
  KDistanceCurve
} from '../types';

const API_BASE = '/api/v1';

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let errorMsg = `API Error: ${res.status} ${res.statusText}`;
    try {
      const errorData = await res.json();
      if (errorData.detail) errorMsg = errorData.detail;
    } catch {
      // fallback to generic message
    }
    throw new Error(errorMsg);
  }
  return res.json();
}

export const api = {
  // Datasets
  async getDatasets(): Promise<{ total: number; items: Dataset[] }> {
    const res = await fetch(`${API_BASE}/datasets`);
    return handleResponse(res);
  },

  async getDataset(id: string): Promise<Dataset> {
    const res = await fetch(`${API_BASE}/datasets/${id}`);
    return handleResponse(res);
  },

  async getDatasetStats(id: string): Promise<DatasetStats> {
    const res = await fetch(`${API_BASE}/datasets/${id}/stats`);
    return handleResponse(res);
  },

  async uploadDataset(file: File, name?: string): Promise<Dataset> {
    const formData = new FormData();
    formData.append('file', file);
    if (name) formData.append('name', name);

    const res = await fetch(`${API_BASE}/datasets/upload`, {
      method: 'POST',
      body: formData,
    });
    return handleResponse(res);
  },

  async seedSampleDatasets(): Promise<Dataset[]> {
    const res = await fetch(`${API_BASE}/datasets/seed-samples`, { method: 'POST' });
    return handleResponse(res);
  },

  async deleteDataset(id: string): Promise<void> {
    const res = await fetch(`${API_BASE}/datasets/${id}`, { method: 'DELETE' });
    if (!res.ok && res.status !== 204) {
      throw new Error(`Failed to delete dataset: ${res.statusText}`);
    }
  },

  // Logs
  async getLogs(
    datasetId: string,
    params: {
      query?: string;
      use_regex?: boolean;
      level?: string;
      service?: string;
      source?: string;
      cluster_id?: number;
      is_anomaly?: boolean;
      sort_by?: string;
      sort_desc?: boolean;
      page?: number;
      page_size?: number;
    } = {}
  ): Promise<PaginatedLogs> {
    const searchParams = new URLSearchParams();
    if (params.query) searchParams.set('query', params.query);
    if (params.use_regex) searchParams.set('use_regex', 'true');
    if (params.level) searchParams.set('level', params.level);
    if (params.service) searchParams.set('service', params.service);
    if (params.source) searchParams.set('source', params.source);
    if (params.cluster_id !== undefined && params.cluster_id !== null) {
      searchParams.set('cluster_id', params.cluster_id.toString());
    }
    if (params.is_anomaly !== undefined && params.is_anomaly !== null) {
      searchParams.set('is_anomaly', params.is_anomaly.toString());
    }
    if (params.sort_by) searchParams.set('sort_by', params.sort_by);
    if (params.sort_desc) searchParams.set('sort_desc', 'true');
    if (params.page) searchParams.set('page', params.page.toString());
    if (params.page_size) searchParams.set('page_size', params.page_size.toString());

    const res = await fetch(`${API_BASE}/logs/${datasetId}?${searchParams.toString()}`);
    return handleResponse(res);
  },

  async getLogDetail(datasetId: string, logId: string): Promise<LogRecord> {
    const res = await fetch(`${API_BASE}/logs/${datasetId}/detail/${logId}`);
    return handleResponse(res);
  },

  // Clustering
  async runClustering(
    datasetId: string,
    config: {
      algorithm: string;
      n_clusters?: number;
      eps?: number;
      min_samples?: number;
      approximate?: boolean;
      linkage?: string;
      feature_type?: string;
      batch_size?: number;
      sample_limit?: number;
      max_features?: number;
      random_state?: number;
    },
    background: boolean = false
  ): Promise<any> {
    const url = background
      ? `${API_BASE}/clustering/${datasetId}/run?background=true`
      : `${API_BASE}/clustering/${datasetId}/run`;
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(config),
    });
    return handleResponse(res);
  },

  async getLatestClustering(datasetId: string): Promise<any> {
    const res = await fetch(`${API_BASE}/clustering/${datasetId}/latest`);
    return handleResponse(res);
  },

  async getElbowCurve(datasetId: string, kMin: number = 2, kMax: number = 8): Promise<ElbowCurve> {
    const res = await fetch(`${API_BASE}/clustering/${datasetId}/elbow?k_min=${kMin}&k_max=${kMax}`);
    return handleResponse(res);
  },

  async getKDistanceCurve(datasetId: string, k: number = 4): Promise<KDistanceCurve> {
    const res = await fetch(`${API_BASE}/clustering/${datasetId}/k-distance?k=${k}`);
    return handleResponse(res);
  },

  // Anomaly Detection
  async runAnomalyDetection(
    datasetId: string,
    config: {
      algorithm: string;
      contamination?: number;
      n_neighbors?: number;
      feature_type?: string;
      max_features?: number;
      random_state?: number;
    },
    background: boolean = false
  ): Promise<any> {
    const url = background
      ? `${API_BASE}/anomalies/${datasetId}/run?background=true`
      : `${API_BASE}/anomalies/${datasetId}/run`;
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(config),
    });
    return handleResponse(res);
  },

  async getTopAnomalies(datasetId: string, limit: number = 50): Promise<any> {
    const res = await fetch(`${API_BASE}/anomalies/${datasetId}/top?limit=${limit}`);
    return handleResponse(res);
  },

  // Visualizations
  async runVisualization(
    datasetId: string,
    config: {
      method: string;
      perplexity?: number;
      sample_limit?: number;
      random_state?: number;
    },
    background: boolean = false
  ): Promise<any> {
    const url = background
      ? `${API_BASE}/visualizations/${datasetId}/run?background=true`
      : `${API_BASE}/visualizations/${datasetId}/run`;
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(config),
    });
    return handleResponse(res);
  },

  async getVisualization(datasetId: string): Promise<VisualizationResult> {
    const res = await fetch(`${API_BASE}/visualizations/${datasetId}`);
    return handleResponse(res);
  },

  // Experiments & Versioning
  async getExperimentMatrix(datasetId: string): Promise<ComparisonMatrix> {
    const res = await fetch(`${API_BASE}/experiments/${datasetId}/matrix`);
    return handleResponse(res);
  },

  async listExperiments(datasetId: string): Promise<ExperimentRecord[]> {
    const res = await fetch(`${API_BASE}/experiments/${datasetId}/list`);
    return handleResponse(res);
  },

  async getActiveExperiments(datasetId: string): Promise<ExperimentRecord[]> {
    const res = await fetch(`${API_BASE}/experiments/${datasetId}/active`);
    return handleResponse(res);
  },

  async activateExperiment(datasetId: string, experimentId: string): Promise<any> {
    const res = await fetch(`${API_BASE}/experiments/${datasetId}/activate/${experimentId}`, {
      method: 'POST'
    });
    return handleResponse(res);
  },

  // Investigation & Pattern Intelligence
  async getPatterns(datasetId: string, limit: number = 50): Promise<PatternAnalysis> {
    const res = await fetch(`${API_BASE}/investigations/patterns/${datasetId}?limit=${limit}`);
    return handleResponse(res);
  },

  async getInvestigationIncidents(datasetId: string): Promise<IncidentCandidate[]> {
    const res = await fetch(`${API_BASE}/investigations/incidents/${datasetId}`);
    return handleResponse(res);
  },

  async listNotes(datasetId: string): Promise<InvestigationNote[]> {
    const res = await fetch(`${API_BASE}/investigations/notes/${datasetId}`);
    return handleResponse(res);
  },

  async createNote(datasetId: string, note: {
    title: string;
    notes: string;
    review_status?: string;
    author?: string;
    log_record_id?: string;
    cluster_id?: number;
    experiment_id?: string;
  }): Promise<InvestigationNote> {
    const res = await fetch(`${API_BASE}/investigations/notes/${datasetId}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(note)
    });
    return handleResponse(res);
  },

  async updateNoteStatus(noteId: string, status: string): Promise<InvestigationNote> {
    const res = await fetch(`${API_BASE}/investigations/notes/${noteId}/status?status=${encodeURIComponent(status)}`, {
      method: 'PATCH'
    });
    return handleResponse(res);
  },

  async deleteNote(noteId: string): Promise<any> {
    const res = await fetch(`${API_BASE}/investigations/notes/${noteId}`, {
      method: 'DELETE'
    });
    return handleResponse(res);
  },

  // Jobs
  async getJobStatus(jobId: string): Promise<any> {
    const res = await fetch(`${API_BASE}/jobs/${jobId}`);
    return handleResponse(res);
  },

  async listJobs(datasetId?: string): Promise<any[]> {
    const url = datasetId ? `${API_BASE}/jobs?dataset_id=${datasetId}` : `${API_BASE}/jobs`;
    const res = await fetch(url);
    return handleResponse(res);
  },

  async cancelJob(jobId: string): Promise<any> {
    const res = await fetch(`${API_BASE}/jobs/${jobId}/cancel`, {
      method: 'POST'
    });
    return handleResponse(res);
  },

  async retryJob(jobId: string): Promise<any> {
    const res = await fetch(`${API_BASE}/jobs/${jobId}/retry`, {
      method: 'POST'
    });
    return handleResponse(res);
  },

  // Reports
  async getJsonReport(datasetId: string): Promise<any> {
    const res = await fetch(`${API_BASE}/reports/${datasetId}/json`);
    return handleResponse(res);
  },

  getCsvExportUrl(datasetId: string): string {
    return `${API_BASE}/reports/${datasetId}/csv`;
  },

  getPdfReportUrl(datasetId: string): string {
    return `${API_BASE}/reports/${datasetId}/pdf`;
  },

  // Settings
  async getSettings(): Promise<any> {
    const res = await fetch(`${API_BASE}/settings`);
    return handleResponse(res);
  },

  // --- V5 ENTERPRISE ADDITIONS ---

  // Live Streaming & Telemetry
  async getLiveStats(): Promise<any> {
    const res = await fetch(`${API_BASE}/live/stats`);
    return handleResponse(res);
  },

  async getLiveBuffer(limit: number = 100): Promise<{ count: number; events: any[] }> {
    const res = await fetch(`${API_BASE}/live/buffer?limit=${limit}`);
    return handleResponse(res);
  },

  async getLiveEvents(limit: number = 100): Promise<any[]> {
    const res = await this.getLiveBuffer(limit);
    return res.events || [];
  },

  async pauseLive(paused: boolean): Promise<{ is_paused: boolean }> {
    const res = await fetch(`${API_BASE}/live/pause?paused=${paused}`, { method: 'POST' });
    return handleResponse(res);
  },

  async clearLiveBuffer(): Promise<{ cleared_events: number; status: string }> {
    const res = await fetch(`${API_BASE}/live/buffer/clear`, { method: 'POST' });
    return handleResponse(res);
  },

  // NEXUS Simulator
  async getNexusStatus(): Promise<any> {
    const res = await fetch(`${API_BASE}/live/nexus/status`);
    return handleResponse(res);
  },

  async startNexus(ratePerSec: number = 5.0, scenario?: string): Promise<any> {
    const url = scenario
      ? `${API_BASE}/live/nexus/start?rate_per_sec=${ratePerSec}&scenario=${encodeURIComponent(scenario)}`
      : `${API_BASE}/live/nexus/start?rate_per_sec=${ratePerSec}`;
    const res = await fetch(url, { method: 'POST' });
    return handleResponse(res);
  },

  async stopNexus(): Promise<any> {
    const res = await fetch(`${API_BASE}/live/nexus/stop`, { method: 'POST' });
    return handleResponse(res);
  },

  async setNexusScenario(scenario: string, durationSec: number = 45): Promise<any> {
    const res = await fetch(
      `${API_BASE}/live/nexus/scenario?scenario=${encodeURIComponent(scenario)}&duration_sec=${durationSec}`,
      { method: 'POST' }
    );
    return handleResponse(res);
  },

  // Behavior Baselines
  async getCurrentBaseline(datasetId?: string): Promise<any> {
    const url = datasetId ? `${API_BASE}/baselines/current?dataset_id=${datasetId}` : `${API_BASE}/baselines/current`;
    const res = await fetch(url);
    return handleResponse(res);
  },

  async calibrateBaseline(datasetId?: string, useLiveBuffer: boolean = true): Promise<any> {
    const params = new URLSearchParams({ use_live_buffer: useLiveBuffer.toString() });
    if (datasetId) params.set('dataset_id', datasetId);
    const res = await fetch(`${API_BASE}/baselines/calibrate?${params.toString()}`, { method: 'POST' });
    return handleResponse(res);
  },

  async classifyBehavior(datasetId?: string, sampleWindow: number = 50): Promise<any> {
    const params = new URLSearchParams({ sample_window: sampleWindow.toString() });
    if (datasetId) params.set('dataset_id', datasetId);
    const res = await fetch(`${API_BASE}/baselines/classify?${params.toString()}`);
    return handleResponse(res);
  },

  async getUnknownPatterns(limit: number = 10): Promise<{ count: number; patterns: any[] }> {
    const res = await fetch(`${API_BASE}/baselines/unknown-patterns?limit=${limit}`);
    return handleResponse(res);
  },

  // Incident Candidates & Correlation
  async getIncidents(params?: { dataset_id?: string; status?: string; severity?: string; service?: string; limit?: number } | string): Promise<any[]> {
    if (typeof params === 'string') {
      const res = await fetch(`${API_BASE}/incidents?dataset_id=${encodeURIComponent(params)}`);
      return handleResponse(res);
    }
    const sp = new URLSearchParams();
    if (params?.dataset_id) sp.set('dataset_id', params.dataset_id);
    if (params?.status) sp.set('status', params.status);
    if (params?.severity) sp.set('severity', params.severity);
    if (params?.service) sp.set('service', params.service);
    if (params?.limit) sp.set('limit', params.limit.toString());
    const res = await fetch(`${API_BASE}/incidents?${sp.toString()}`);
    return handleResponse(res);
  },

  async getIncidentDetail(id: string): Promise<any> {
    const res = await fetch(`${API_BASE}/incidents/${id}`);
    return handleResponse(res);
  },

  async triggerCorrelation(datasetId?: string, sampleWindow: number = 100): Promise<any> {
    const params = new URLSearchParams({ sample_window: sampleWindow.toString() });
    if (datasetId) params.set('dataset_id', datasetId);
    const res = await fetch(`${API_BASE}/incidents/correlate?${params.toString()}`, { method: 'POST' });
    return handleResponse(res);
  },

  async updateIncidentStatus(id: string, status: string, notes?: string): Promise<any> {
    const sp = new URLSearchParams({ status });
    if (notes) sp.set('notes', notes);
    const res = await fetch(`${API_BASE}/incidents/${id}/status?${sp.toString()}`, { method: 'PATCH' });
    return handleResponse(res);
  },

  async verifyIncidentRecovery(id: string, windowSize: number = 30): Promise<any> {
    const res = await fetch(`${API_BASE}/incidents/${id}/verify-recovery?window_size=${windowSize}`, { method: 'POST' });
    return handleResponse(res);
  },

  // Incident Lab
  async getLabScenarios(): Promise<{ count: number; scenarios: any[] }> {
    const res = await fetch(`${API_BASE}/incident-lab/scenarios`);
    return handleResponse(res);
  },

  async runLabScenario(scenarioId: string, sampleSize: number = 35): Promise<any> {
    const res = await fetch(`${API_BASE}/incident-lab/run?scenario_id=${encodeURIComponent(scenarioId)}&sample_size=${sampleSize}`, {
      method: 'POST'
    });
    return handleResponse(res);
  },

  async resetLab(): Promise<any> {
    const res = await fetch(`${API_BASE}/incident-lab/reset`, { method: 'POST' });
    return handleResponse(res);
  },

  // ML Execution Lab & Model Advisor
  async inspectMLPipeline(customLogs?: string[], datasetId?: string): Promise<any> {
    const url = datasetId ? `${API_BASE}/ml-lab/inspect?dataset_id=${datasetId}` : `${API_BASE}/ml-lab/inspect`;
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(customLogs || null)
    });
    return handleResponse(res);
  },

  async calculateSimilarity(messageA: string, messageB: string): Promise<any> {
    const res = await fetch(`${API_BASE}/ml-lab/similarity`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message_a: messageA, message_b: messageB })
    });
    return handleResponse(res);
  },

  async analyzeModelAdvisor(customLogs?: string[], datasetId?: string): Promise<any> {
    const url = datasetId ? `${API_BASE}/ml-lab/advisor/analyze?dataset_id=${datasetId}` : `${API_BASE}/ml-lab/advisor/analyze`;
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(customLogs || null)
    });
    return handleResponse(res);
  },

  // System & Diagnostics
  async getSystemInfo(): Promise<any> {
    const res = await fetch(`${API_BASE}/system/info`);
    return handleResponse(res);
  },

  async runDiagnostics(): Promise<any> {
    const res = await fetch(`${API_BASE}/system/diagnostics/run`, { method: 'POST' });
    return handleResponse(res);
  },

  // Unknown Log Pattern Analyzer
  async analyzeUnknownPattern(rawLog: string, datasetId?: string, service?: string): Promise<any> {
    const res = await fetch(`${API_BASE}/baselines/unknown-patterns/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ raw_log: rawLog, dataset_id: datasetId, service: service })
    });
    return handleResponse(res);
  },

  // Incident Replay Studio
  async getReplayScenarios(): Promise<any[]> {
    const res = await fetch(`${API_BASE}/incidents/replay/scenarios`);
    return handleResponse(res);
  },

  async prepareIncidentReplay(config: { dataset_id?: string; scenario_id?: string; speed_factor?: number; limit?: number }): Promise<any> {
    const res = await fetch(`${API_BASE}/incidents/replay/prepare`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(config)
    });
    return handleResponse(res);
  },

  // Association Rule Mining
  async mineAssociationRules(
    customLogs?: string[],
    datasetId?: string,
    windowSize: number = 5,
    minSupport: number = 0.08,
    minConfidence: number = 0.40
  ): Promise<any> {
    const url = datasetId
      ? `${API_BASE}/ml-lab/association-rules?dataset_id=${datasetId}&window_size=${windowSize}&min_support=${minSupport}&min_confidence=${minConfidence}`
      : `${API_BASE}/ml-lab/association-rules?window_size=${windowSize}&min_support=${minSupport}&min_confidence=${minConfidence}`;
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(customLogs || null)
    });
    return handleResponse(res);
  },

  // NEXUS Commerce API
  async getCommerceProducts(): Promise<any[]> {
    const res = await fetch(`${API_BASE}/nexus-commerce/products`);
    return handleResponse(res);
  },

  async getCommerceCart(): Promise<any> {
    const res = await fetch(`${API_BASE}/nexus-commerce/cart`);
    return handleResponse(res);
  },

  async addToCommerceCart(productId: string, quantity: number = 1): Promise<any> {
    const res = await fetch(`${API_BASE}/nexus-commerce/cart/items`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ product_id: productId, quantity })
    });
    return handleResponse(res);
  },

  async removeFromCommerceCart(itemId: string): Promise<any> {
    const res = await fetch(`${API_BASE}/nexus-commerce/cart/items/${itemId}`, {
      method: 'DELETE'
    });
    return handleResponse(res);
  },

  async checkoutCommerce(paymentMethod: string = 'credit_card'): Promise<any> {
    const res = await fetch(`${API_BASE}/nexus-commerce/checkout`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ payment_method: paymentMethod })
    });
    return handleResponse(res);
  },

  async getCommerceFaults(): Promise<any[]> {
    const res = await fetch(`${API_BASE}/nexus-commerce/faults`);
    return handleResponse(res);
  },

  async setCommerceFault(faultType: string, active: boolean, errorRate: number = 1.0): Promise<any> {
    const res = await fetch(`${API_BASE}/nexus-commerce/faults`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ fault_type: faultType, active, error_rate: errorRate })
    });
    return handleResponse(res);
  },

  async resetCommerceFaults(): Promise<any> {
    const res = await fetch(`${API_BASE}/nexus-commerce/faults/reset`, {
      method: 'POST'
    });
    return handleResponse(res);
  },

  async getCommerceOrders(): Promise<any[]> {
    const res = await fetch(`${API_BASE}/nexus-commerce/orders`);
    return handleResponse(res);
  }
};
