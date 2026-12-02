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

export const AUTH_TOKEN_KEY = 'logcluster_auth_token';
export const AUTH_USER_KEY = 'logcluster_auth_user';
export const COMMERCE_TOKEN_KEY = 'logcluster_commerce_token';
export const COMMERCE_USER_KEY = 'logcluster_commerce_user';

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  role: 'ADMIN' | 'ANALYST' | 'VIEWER' | string;
  is_demo?: boolean;
}

export interface AuthStatusResponse {
  auth_required: boolean;
  demo_mode_enabled: boolean;
  admin_initialized: boolean;
  user?: AuthUser | null;
}

export interface ApiKeyRecord {
  id: string;
  name: string;
  key_prefix: string;
  is_active: boolean;
  created_at: string;
  api_key?: string;
}

function getCookie(name: string): string | null {
  if (typeof document === 'undefined') return null;
  const match = document.cookie.split('; ').find((c) => c.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.split('=').slice(1).join('=')) : null;
}

export function getAuthToken(): string | null {
  try {
    return localStorage.getItem(AUTH_TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setAuthToken(token: string | null, user?: AuthUser | null): void {
  try {
    if (token) localStorage.setItem(AUTH_TOKEN_KEY, token);
    else localStorage.removeItem(AUTH_TOKEN_KEY);
    if (user !== undefined) {
      if (user) localStorage.setItem(AUTH_USER_KEY, JSON.stringify(user));
      else localStorage.removeItem(AUTH_USER_KEY);
    }
    window.dispatchEvent(new CustomEvent('logcluster-auth-changed', { detail: { user: user ?? null } }));
  } catch {
    // ignore storage errors
  }
}

export function getStoredUser(): AuthUser | null {
  try {
    const raw = localStorage.getItem(AUTH_USER_KEY);
    return raw ? (JSON.parse(raw) as AuthUser) : null;
  } catch {
    return null;
  }
}

export function getCommerceToken(): string | null {
  try {
    return localStorage.getItem(COMMERCE_TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setCommerceSession(token: string | null, user?: any): void {
  try {
    if (token) localStorage.setItem(COMMERCE_TOKEN_KEY, token);
    else localStorage.removeItem(COMMERCE_TOKEN_KEY);
    if (user !== undefined) {
      if (user) localStorage.setItem(COMMERCE_USER_KEY, JSON.stringify(user));
      else localStorage.removeItem(COMMERCE_USER_KEY);
    }
  } catch {
    // ignore
  }
}

export function getStoredCommerceUser(): any | null {
  try {
    const raw = localStorage.getItem(COMMERCE_USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

async function apiFetch(input: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers || {});
  const isCommerce = input.includes('/nexus-commerce/');
  const token = isCommerce ? (getCommerceToken() || getAuthToken()) : getAuthToken();

  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  const csrf = getCookie('lc_csrf') || getCookie('logcluster_csrf');
  if (csrf && !headers.has('X-CSRF-Token')) {
    headers.set('X-CSRF-Token', csrf);
  }

  return window.fetch(input, {
    ...init,
    headers,
    credentials: init.credentials || 'same-origin',
  });
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let errorMsg = `API Error: ${res.status} ${res.statusText}`;
    try {
      const errorData = await res.json();
      if (typeof errorData.detail === 'string') {
        errorMsg = errorData.detail;
      } else if (Array.isArray(errorData.detail)) {
        errorMsg = errorData.detail.map((d: any) => d?.msg || JSON.stringify(d)).join('; ');
      }
    } catch {
      // fallback to generic message
    }
    if (res.status === 401 && typeof window !== 'undefined') {
      window.dispatchEvent(new CustomEvent('logcluster-auth-required', { detail: { message: errorMsg } }));
    }
    throw new Error(errorMsg);
  }
  return res.json();
}

export const api = {
  // Authentication & Workspace Identity
  async authStatus(): Promise<AuthStatusResponse> {
    const res = await apiFetch(`${API_BASE}/auth/status`);
    return handleResponse(res);
  },

  async authRegister(email: string, password: string, full_name: string): Promise<{ access_token: string; user: AuthUser }> {
    const res = await apiFetch(`${API_BASE}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password, full_name }),
    });
    const data = await handleResponse<{ access_token: string; user: AuthUser }>(res);
    setAuthToken(data.access_token, data.user);
    return data;
  },

  async authLogin(email: string, password: string): Promise<{ access_token: string; user: AuthUser }> {
    const res = await apiFetch(`${API_BASE}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    });
    const data = await handleResponse<{ access_token: string; user: AuthUser }>(res);
    setAuthToken(data.access_token, data.user);
    return data;
  },

  async authDemoSession(role: 'ANALYST' | 'VIEWER' = 'ANALYST'): Promise<{ access_token: string; user: AuthUser }> {
    const res = await apiFetch(`${API_BASE}/auth/demo-session?role=${encodeURIComponent(role)}`, {
      method: 'POST',
    });
    const data = await handleResponse<{ access_token: string; user: AuthUser }>(res);
    setAuthToken(data.access_token, data.user);
    return data;
  },

  async authBootstrapAdmin(email: string, password: string, full_name: string): Promise<{ access_token: string; user: AuthUser }> {
    const res = await apiFetch(`${API_BASE}/auth/bootstrap-admin`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password, full_name }),
    });
    const data = await handleResponse<{ access_token: string; user: AuthUser }>(res);
    setAuthToken(data.access_token, data.user);
    return data;
  },

  async authMe(): Promise<AuthUser> {
    const res = await apiFetch(`${API_BASE}/auth/me`);
    return handleResponse(res);
  },

  async authLogout(): Promise<void> {
    try {
      await apiFetch(`${API_BASE}/auth/logout`, { method: 'POST' });
    } finally {
      setAuthToken(null, null);
    }
  },

  async listApiKeys(): Promise<ApiKeyRecord[]> {
    const res = await apiFetch(`${API_BASE}/auth/api-keys`);
    return handleResponse(res);
  },

  async createApiKey(name: string): Promise<ApiKeyRecord> {
    const res = await apiFetch(`${API_BASE}/auth/api-keys`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name }),
    });
    return handleResponse(res);
  },

  async globalSearch(query: string): Promise<{ query: string; total: number; results: any[] }> {
    const res = await apiFetch(`${API_BASE}/system/search?q=${encodeURIComponent(query)}`);
    const raw = await handleResponse<any>(res);
    const results: any[] = [
      ...(raw.modules || []).map((m: any) => ({
        kind: 'MODULE',
        id: m.route,
        title: m.title,
        subtitle: m.keywords,
        route: m.route,
      })),
      ...(raw.datasets || []).map((d: any) => ({
        kind: 'DATASET',
        id: d.id,
        dataset_id: d.id,
        title: d.name,
        subtitle: `${d.format} • ${d.parsed_count} logs`,
        route: '/logs',
      })),
      ...(raw.logs || []).map((l: any) => ({
        kind: 'LOG',
        id: l.id,
        dataset_id: l.dataset_id,
        title: `[${l.level}] ${l.service} (Line #${l.line_number})`,
        subtitle: l.message,
        route: '/logs',
      })),
    ];
    return { query: raw.query || query, total: results.length, results };
  },

  async getNotifications(): Promise<{ unread_count: number; items: any[] }> {
    const res = await apiFetch(`${API_BASE}/system/notifications`);
    return handleResponse(res);
  },

  async downloadBlob(urlPath: string, fallbackFilename: string): Promise<void> {
    const url = urlPath.startsWith('/api') ? urlPath : `${API_BASE}${urlPath}`;
    const res = await apiFetch(url);
    if (!res.ok) {
      await handleResponse(res);
      return;
    }
    const blob = await res.blob();
    const disp = res.headers.get('Content-Disposition') || '';
    const match = disp.match(/filename="?([^";]+)"?/i);
    const filename = match?.[1] || fallbackFilename;
    const blobUrl = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = blobUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(blobUrl);
  },
  // Datasets
  async getDatasets(): Promise<{ total: number; items: Dataset[] }> {
    const res = await apiFetch(`${API_BASE}/datasets`);
    return handleResponse(res);
  },

  async getDataset(id: string): Promise<Dataset> {
    const res = await apiFetch(`${API_BASE}/datasets/${id}`);
    return handleResponse(res);
  },

  async getDatasetStats(id: string): Promise<DatasetStats> {
    const res = await apiFetch(`${API_BASE}/datasets/${id}/stats`);
    return handleResponse(res);
  },

  async uploadDataset(file: File, name?: string): Promise<Dataset> {
    const formData = new FormData();
    formData.append('file', file);
    if (name) formData.append('name', name);

    const res = await apiFetch(`${API_BASE}/datasets/upload`, {
      method: 'POST',
      body: formData,
    });
    return handleResponse(res);
  },

  async seedSampleDatasets(): Promise<Dataset[]> {
    const res = await apiFetch(`${API_BASE}/datasets/seed-samples`, { method: 'POST' });
    return handleResponse(res);
  },

  async deleteDataset(id: string): Promise<void> {
    const res = await apiFetch(`${API_BASE}/datasets/${id}`, { method: 'DELETE' });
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
      start_time?: string;
      end_time?: string;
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
    if (params.start_time) searchParams.set('start_time', params.start_time);
    if (params.end_time) searchParams.set('end_time', params.end_time);
    if (params.sort_by) searchParams.set('sort_by', params.sort_by);
    if (params.sort_desc) searchParams.set('sort_desc', 'true');
    if (params.page) searchParams.set('page', params.page.toString());
    if (params.page_size) searchParams.set('page_size', params.page_size.toString());

    const res = await apiFetch(`${API_BASE}/logs/${datasetId}?${searchParams.toString()}`);
    return handleResponse(res);
  },

  async exportLogs(
    datasetId: string,
    params: {
      query?: string;
      use_regex?: boolean;
      level?: string;
      service?: string;
      cluster_id?: number;
      is_anomaly?: boolean;
      start_time?: string;
      end_time?: string;
    } = {},
    format: 'csv' | 'json' = 'csv'
  ): Promise<void> {
    const searchParams = new URLSearchParams();
    searchParams.set('format', format);
    if (params.query) searchParams.set('query', params.query);
    if (params.use_regex) searchParams.set('use_regex', 'true');
    if (params.level) searchParams.set('level', params.level);
    if (params.service) searchParams.set('service', params.service);
    if (params.cluster_id !== undefined && params.cluster_id !== null) {
      searchParams.set('cluster_id', params.cluster_id.toString());
    }
    if (params.is_anomaly !== undefined && params.is_anomaly !== null) {
      searchParams.set('is_anomaly', params.is_anomaly.toString());
    }
    if (params.start_time) searchParams.set('start_time', params.start_time);
    if (params.end_time) searchParams.set('end_time', params.end_time);

    await this.downloadBlob(
      `/logs/${datasetId}/export?${searchParams.toString()}`,
      `logcluster_logs_${datasetId}.${format}`
    );
  },

  async getLogDetail(datasetId: string, logId: string): Promise<LogRecord> {
    const res = await apiFetch(`${API_BASE}/logs/${datasetId}/detail/${logId}`);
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
    const res = await apiFetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(config),
    });
    return handleResponse(res);
  },

  async getLatestClustering(datasetId: string): Promise<any> {
    const res = await apiFetch(`${API_BASE}/clustering/${datasetId}/latest`);
    return handleResponse(res);
  },

  async getElbowCurve(datasetId: string, kMin: number = 2, kMax: number = 8): Promise<ElbowCurve> {
    const res = await apiFetch(`${API_BASE}/clustering/${datasetId}/elbow?k_min=${kMin}&k_max=${kMax}`);
    return handleResponse(res);
  },

  async getKDistanceCurve(datasetId: string, k: number = 4): Promise<KDistanceCurve> {
    const res = await apiFetch(`${API_BASE}/clustering/${datasetId}/k-distance?k=${k}`);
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
    const res = await apiFetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(config),
    });
    return handleResponse(res);
  },

  async getTopAnomalies(datasetId: string, limit: number = 50): Promise<any> {
    const res = await apiFetch(`${API_BASE}/anomalies/${datasetId}/top?limit=${limit}`);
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
    const res = await apiFetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(config),
    });
    return handleResponse(res);
  },

  async getVisualization(datasetId: string): Promise<VisualizationResult> {
    const res = await apiFetch(`${API_BASE}/visualizations/${datasetId}`);
    return handleResponse(res);
  },

  // Experiments & Versioning
  async getExperimentMatrix(datasetId: string): Promise<ComparisonMatrix> {
    const res = await apiFetch(`${API_BASE}/experiments/${datasetId}/matrix`);
    return handleResponse(res);
  },

  async listExperiments(datasetId: string): Promise<ExperimentRecord[]> {
    const res = await apiFetch(`${API_BASE}/experiments/${datasetId}/list`);
    return handleResponse(res);
  },

  async getActiveExperiments(datasetId: string): Promise<ExperimentRecord[]> {
    const res = await apiFetch(`${API_BASE}/experiments/${datasetId}/active`);
    return handleResponse(res);
  },

  async activateExperiment(datasetId: string, experimentId: string): Promise<any> {
    const res = await apiFetch(`${API_BASE}/experiments/${datasetId}/activate/${experimentId}`, {
      method: 'POST'
    });
    return handleResponse(res);
  },

  // Investigation & Pattern Intelligence
  async getPatterns(datasetId: string, limit: number = 50): Promise<PatternAnalysis> {
    const res = await apiFetch(`${API_BASE}/investigations/patterns/${datasetId}?limit=${limit}`);
    return handleResponse(res);
  },

  async getInvestigationIncidents(datasetId: string): Promise<IncidentCandidate[]> {
    const res = await apiFetch(`${API_BASE}/investigations/incidents/${datasetId}`);
    return handleResponse(res);
  },

  async listNotes(datasetId: string): Promise<InvestigationNote[]> {
    const res = await apiFetch(`${API_BASE}/investigations/notes/${datasetId}`);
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
    const res = await apiFetch(`${API_BASE}/investigations/notes/${datasetId}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(note)
    });
    return handleResponse(res);
  },

  async updateNoteStatus(noteId: string, status: string): Promise<InvestigationNote> {
    const res = await apiFetch(`${API_BASE}/investigations/notes/${noteId}/status`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ review_status: status, status })
    });
    return handleResponse(res);
  },

  async deleteNote(noteId: string): Promise<any> {
    const res = await apiFetch(`${API_BASE}/investigations/notes/${noteId}`, {
      method: 'DELETE'
    });
    return handleResponse(res);
  },

  // Jobs
  async getJobStatus(jobId: string): Promise<any> {
    const res = await apiFetch(`${API_BASE}/jobs/${jobId}`);
    return handleResponse(res);
  },

  async listJobs(datasetId?: string): Promise<any[]> {
    const url = datasetId ? `${API_BASE}/jobs?dataset_id=${datasetId}` : `${API_BASE}/jobs`;
    const res = await apiFetch(url);
    return handleResponse(res);
  },

  async cancelJob(jobId: string): Promise<any> {
    const res = await apiFetch(`${API_BASE}/jobs/${jobId}/cancel`, {
      method: 'POST'
    });
    return handleResponse(res);
  },

  async retryJob(jobId: string): Promise<any> {
    const res = await apiFetch(`${API_BASE}/jobs/${jobId}/retry`, {
      method: 'POST'
    });
    return handleResponse(res);
  },

  // Reports
  async getJsonReport(datasetId: string): Promise<any> {
    const res = await apiFetch(`${API_BASE}/reports/${datasetId}/json`);
    return handleResponse(res);
  },

  getCsvExportUrl(datasetId: string): string {
    return `${API_BASE}/reports/${datasetId}/csv`;
  },

  getPdfReportUrl(datasetId: string): string {
    return `${API_BASE}/reports/${datasetId}/pdf`;
  },

  async downloadReportCsv(datasetId: string): Promise<void> {
    await this.downloadBlob(`/reports/${datasetId}/csv`, `logcluster_labeled_${datasetId}.csv`);
  },

  async downloadReportPdf(datasetId: string): Promise<void> {
    await this.downloadBlob(`/reports/${datasetId}/pdf`, `logcluster_report_${datasetId}.pdf`);
  },

  // Settings
  async getSettings(): Promise<any> {
    const res = await apiFetch(`${API_BASE}/settings`);
    return handleResponse(res);
  },

  // --- V5 ENTERPRISE ADDITIONS ---

  // Live Streaming & Telemetry
  async getLiveStats(): Promise<any> {
    const res = await apiFetch(`${API_BASE}/live/stats`);
    return handleResponse(res);
  },

  async getLiveBuffer(limit: number = 100): Promise<{ count: number; events: any[] }> {
    const res = await apiFetch(`${API_BASE}/live/buffer?limit=${limit}`);
    return handleResponse(res);
  },

  async getLiveEvents(limit: number = 100): Promise<any[]> {
    const res = await this.getLiveBuffer(limit);
    return res.events || [];
  },

  async pauseLive(paused: boolean): Promise<{ is_paused: boolean }> {
    const res = await apiFetch(`${API_BASE}/live/pause?paused=${paused}`, { method: 'POST' });
    return handleResponse(res);
  },

  async clearLiveBuffer(): Promise<{ cleared_events: number; status: string }> {
    const res = await apiFetch(`${API_BASE}/live/buffer/clear`, { method: 'POST' });
    return handleResponse(res);
  },

  // NEXUS Simulator
  async getNexusStatus(): Promise<any> {
    const res = await apiFetch(`${API_BASE}/live/nexus/status`);
    return handleResponse(res);
  },

  async startNexus(ratePerSec: number = 5.0, scenario?: string): Promise<any> {
    const url = scenario
      ? `${API_BASE}/live/nexus/start?rate_per_sec=${ratePerSec}&scenario=${encodeURIComponent(scenario)}`
      : `${API_BASE}/live/nexus/start?rate_per_sec=${ratePerSec}`;
    const res = await apiFetch(url, { method: 'POST' });
    return handleResponse(res);
  },

  async stopNexus(): Promise<any> {
    const res = await apiFetch(`${API_BASE}/live/nexus/stop`, { method: 'POST' });
    return handleResponse(res);
  },

  async setNexusScenario(scenario: string, durationSec: number = 45): Promise<any> {
    const res = await apiFetch(
      `${API_BASE}/live/nexus/scenario?scenario=${encodeURIComponent(scenario)}&duration_sec=${durationSec}`,
      { method: 'POST' }
    );
    return handleResponse(res);
  },

  async setNexusRate(ratePerSec: number): Promise<any> {
    const res = await apiFetch(
      `${API_BASE}/live/nexus/rate?rate_per_sec=${encodeURIComponent(ratePerSec)}`,
      { method: 'POST' }
    );
    return handleResponse(res);
  },

  // Behavior Baselines
  async getCurrentBaseline(datasetId?: string): Promise<any> {
    const url = datasetId ? `${API_BASE}/baselines/current?dataset_id=${datasetId}` : `${API_BASE}/baselines/current`;
    const res = await apiFetch(url);
    return handleResponse(res);
  },

  async calibrateBaseline(datasetId?: string, useLiveBuffer: boolean = true): Promise<any> {
    const params = new URLSearchParams({ use_live_buffer: useLiveBuffer.toString() });
    if (datasetId) params.set('dataset_id', datasetId);
    const res = await apiFetch(`${API_BASE}/baselines/calibrate?${params.toString()}`, { method: 'POST' });
    return handleResponse(res);
  },

  async classifyBehavior(datasetId?: string, sampleWindow: number = 50): Promise<any> {
    const params = new URLSearchParams({ sample_window: sampleWindow.toString() });
    if (datasetId) params.set('dataset_id', datasetId);
    const res = await apiFetch(`${API_BASE}/baselines/classify?${params.toString()}`);
    return handleResponse(res);
  },

  async getUnknownPatterns(limit: number = 10): Promise<{ count: number; patterns: any[] }> {
    const res = await apiFetch(`${API_BASE}/baselines/unknown-patterns?limit=${limit}`);
    return handleResponse(res);
  },

  // Incident Candidates & Correlation
  async getIncidents(params?: { dataset_id?: string; status?: string; severity?: string; service?: string; limit?: number } | string): Promise<any[]> {
    if (typeof params === 'string') {
      const res = await apiFetch(`${API_BASE}/incidents?dataset_id=${encodeURIComponent(params)}`);
      return handleResponse(res);
    }
    const sp = new URLSearchParams();
    if (params?.dataset_id) sp.set('dataset_id', params.dataset_id);
    if (params?.status) sp.set('status', params.status);
    if (params?.severity) sp.set('severity', params.severity);
    if (params?.service) sp.set('service', params.service);
    if (params?.limit) sp.set('limit', params.limit.toString());
    const res = await apiFetch(`${API_BASE}/incidents?${sp.toString()}`);
    return handleResponse(res);
  },

  async getIncidentDetail(id: string): Promise<any> {
    const res = await apiFetch(`${API_BASE}/incidents/${id}`);
    return handleResponse(res);
  },

  async triggerCorrelation(datasetId?: string, sampleWindow: number = 100): Promise<any> {
    const params = new URLSearchParams({ sample_window: sampleWindow.toString() });
    if (datasetId) params.set('dataset_id', datasetId);
    const res = await apiFetch(`${API_BASE}/incidents/correlate?${params.toString()}`, { method: 'POST' });
    return handleResponse(res);
  },

  async updateIncidentStatus(id: string, status: string, notes?: string): Promise<any> {
    const sp = new URLSearchParams({ status });
    if (notes) sp.set('notes', notes);
    const res = await apiFetch(`${API_BASE}/incidents/${id}/status?${sp.toString()}`, { method: 'PATCH' });
    return handleResponse(res);
  },

  async verifyIncidentRecovery(id: string, windowSize: number = 30): Promise<any> {
    const res = await apiFetch(`${API_BASE}/incidents/${id}/verify-recovery?window_size=${windowSize}`, { method: 'POST' });
    return handleResponse(res);
  },

  // Incident Lab
  async getLabScenarios(): Promise<{ count: number; scenarios: any[] }> {
    const res = await apiFetch(`${API_BASE}/incident-lab/scenarios`);
    return handleResponse(res);
  },

  async runLabScenario(scenarioId: string, sampleSize: number = 35): Promise<any> {
    const res = await apiFetch(`${API_BASE}/incident-lab/run?scenario_id=${encodeURIComponent(scenarioId)}&sample_size=${sampleSize}`, {
      method: 'POST'
    });
    return handleResponse(res);
  },

  async resetLab(): Promise<any> {
    const res = await apiFetch(`${API_BASE}/incident-lab/reset`, { method: 'POST' });
    return handleResponse(res);
  },

  // ML Execution Lab & Model Advisor
  async inspectMLPipeline(customLogs?: string[], datasetId?: string): Promise<any> {
    const url = datasetId ? `${API_BASE}/ml-lab/inspect?dataset_id=${datasetId}` : `${API_BASE}/ml-lab/inspect`;
    const res = await apiFetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(customLogs || null)
    });
    return handleResponse(res);
  },

  async calculateSimilarity(messageA: string, messageB: string): Promise<any> {
    const res = await apiFetch(`${API_BASE}/ml-lab/similarity`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message_a: messageA, message_b: messageB })
    });
    return handleResponse(res);
  },

  async analyzeModelAdvisor(customLogs?: string[], datasetId?: string): Promise<any> {
    const url = datasetId ? `${API_BASE}/ml-lab/advisor/analyze?dataset_id=${datasetId}` : `${API_BASE}/ml-lab/advisor/analyze`;
    const res = await apiFetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(customLogs || null)
    });
    return handleResponse(res);
  },

  // System & Diagnostics
  async getSystemInfo(): Promise<any> {
    const res = await apiFetch(`${API_BASE}/system/info`);
    return handleResponse(res);
  },

  async runDiagnostics(): Promise<any> {
    const res = await apiFetch(`${API_BASE}/system/diagnostics/run`, { method: 'POST' });
    return handleResponse(res);
  },

  // Unknown Log Pattern Analyzer
  async analyzeUnknownPattern(rawLog: string, datasetId?: string, service?: string): Promise<any> {
    const res = await apiFetch(`${API_BASE}/baselines/unknown-patterns/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ raw_log: rawLog, dataset_id: datasetId, service: service })
    });
    return handleResponse(res);
  },

  // Incident Replay Studio
  async getReplayScenarios(): Promise<any[]> {
    const res = await apiFetch(`${API_BASE}/incidents/replay/scenarios`);
    return handleResponse(res);
  },

  async prepareIncidentReplay(config: { dataset_id?: string; scenario_id?: string; speed_factor?: number; limit?: number }): Promise<any> {
    const res = await apiFetch(`${API_BASE}/incidents/replay/prepare`, {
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
    const res = await apiFetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(customLogs || null)
    });
    return handleResponse(res);
  },

  // NEXUS Commerce API
  async commerceRegister(email: string, password: string, fullName: string = 'Shopper'): Promise<any> {
    const res = await apiFetch(`${API_BASE}/nexus-commerce/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password, full_name: fullName })
    });
    const data = await handleResponse<any>(res);
    if (data?.access_token) setCommerceSession(data.access_token, data.user);
    return data;
  },

  async commerceLogin(email: string, password: string): Promise<any> {
    const res = await apiFetch(`${API_BASE}/nexus-commerce/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password })
    });
    const data = await handleResponse<any>(res);
    if (data?.access_token) setCommerceSession(data.access_token, data.user);
    return data;
  },

  async commerceLogout(): Promise<void> {
    try {
      await apiFetch(`${API_BASE}/nexus-commerce/auth/logout`, { method: 'POST' });
    } finally {
      setCommerceSession(null, null);
    }
  },

  async getCommerceProducts(params?: { search?: string; category?: string }): Promise<any[]> {
    const sp = new URLSearchParams();
    if (params?.search) sp.set('search', params.search);
    if (params?.category) sp.set('category', params.category);
    const qs = sp.toString() ? `?${sp.toString()}` : '';
    const res = await apiFetch(`${API_BASE}/nexus-commerce/products${qs}`);
    return handleResponse(res);
  },

  async getCommerceProduct(productId: string): Promise<any> {
    const res = await apiFetch(`${API_BASE}/nexus-commerce/products/${productId}`);
    return handleResponse(res);
  },

  async updateCommerceInventory(productId: string, stockQuantity: number): Promise<any> {
    const res = await apiFetch(`${API_BASE}/nexus-commerce/products/${productId}/inventory`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ stock_quantity: stockQuantity })
    });
    return handleResponse(res);
  },

  async getCommerceCart(): Promise<any> {
    const res = await apiFetch(`${API_BASE}/nexus-commerce/cart`);
    return handleResponse(res);
  },

  async addToCommerceCart(productId: string, quantity: number = 1): Promise<any> {
    const res = await apiFetch(`${API_BASE}/nexus-commerce/cart/items`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ product_id: productId, quantity })
    });
    return handleResponse(res);
  },

  async updateCommerceCartItem(itemId: string, quantity: number): Promise<any> {
    const res = await apiFetch(`${API_BASE}/nexus-commerce/cart/items/${itemId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ quantity })
    });
    return handleResponse(res);
  },

  async removeFromCommerceCart(itemId: string): Promise<any> {
    const res = await apiFetch(`${API_BASE}/nexus-commerce/cart/items/${itemId}`, {
      method: 'DELETE'
    });
    return handleResponse(res);
  },

  async clearCommerceCart(): Promise<any> {
    const res = await apiFetch(`${API_BASE}/nexus-commerce/cart/clear`, {
      method: 'POST'
    });
    return handleResponse(res);
  },

  async checkoutCommerce(paymentMethod: string = 'credit_card', shippingAddress: string = '100 Observability Way, Sandbox Campus'): Promise<any> {
    const res = await apiFetch(`${API_BASE}/nexus-commerce/checkout`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ payment_method: paymentMethod, shipping_address: shippingAddress })
    });
    return handleResponse(res);
  },

  async getCommerceFaults(): Promise<any[]> {
    const res = await apiFetch(`${API_BASE}/nexus-commerce/faults`);
    return handleResponse(res);
  },

  async setCommerceFault(faultType: string, active: boolean, errorRate: number = 1.0): Promise<any> {
    const res = await apiFetch(`${API_BASE}/nexus-commerce/faults`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ fault_id: faultType, fault_type: faultType, active, error_rate: errorRate })
    });
    return handleResponse(res);
  },

  async resetCommerceFaults(): Promise<any> {
    const res = await apiFetch(`${API_BASE}/nexus-commerce/faults/reset`, {
      method: 'POST'
    });
    return handleResponse(res);
  },

  async getCommerceOrders(): Promise<any[]> {
    const res = await apiFetch(`${API_BASE}/nexus-commerce/orders`);
    return handleResponse(res);
  }
};
