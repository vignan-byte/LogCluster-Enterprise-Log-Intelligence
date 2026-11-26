import React, { useState, useEffect } from 'react';
import { api } from '../services/api';
import { Settings, ShieldCheck, HardDrive, Cpu, Terminal, Moon, Sun, CheckCircle, Activity, Download, RefreshCw, AlertCircle } from 'lucide-react';

export const SettingsPage: React.FC = () => {
  const [settingsData, setSettingsData] = useState<any>(null);
  const [diagnosticsData, setDiagnosticsData] = useState<any>(null);
  const [runningDiag, setRunningDiag] = useState<boolean>(false);
  const [theme, setTheme] = useState<'dark' | 'light'>(() => {
    return document.documentElement.classList.contains('dark') ? 'dark' : 'light';
  });

  useEffect(() => {
    api.getSettings().then(setSettingsData).catch(console.error);
    handleRunDiagnostics();
  }, []);

  const handleRunDiagnostics = async () => {
    setRunningDiag(true);
    try {
      const diag = await api.runDiagnostics();
      setDiagnosticsData(diag);
    } catch (err) {
      console.error('Diagnostics failed', err);
    } finally {
      setRunningDiag(false);
    }
  };

  const handleExportDiagnostics = () => {
    if (!diagnosticsData) return;
    const blob = new Blob([JSON.stringify(diagnosticsData, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `logcluster_diagnostics_${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleThemeChange = (newTheme: 'dark' | 'light') => {
    setTheme(newTheme);
    if (newTheme === 'dark') {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
  };

  return (
    <div className="space-y-6 max-w-4xl">
      {/* Header */}
      <div>
        <h2 className="text-xl font-bold text-slate-100 tracking-tight flex items-center gap-2">
          <Settings className="w-5 h-5 text-slate-400" />
          <span>Platform Settings & Environment</span>
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Configure application defaults, inspect runtime boundaries, and view environment configurations.
        </p>
      </div>

      {/* Theme Preference */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
        <h4 className="text-sm font-semibold text-slate-200">Interface Theme</h4>
        <div className="flex items-center gap-3">
          <button
            onClick={() => handleThemeChange('dark')}
            className={`flex items-center gap-2 px-4 py-2 rounded-lg border text-xs font-semibold transition ${
              theme === 'dark'
                ? 'bg-blue-600/20 text-blue-400 border-blue-500/40 shadow-sm'
                : 'bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200'
            }`}
          >
            <Moon className="w-4 h-4 text-indigo-400" />
            <span>Dark First (Enterprise Obsidian)</span>
          </button>

          <button
            onClick={() => handleThemeChange('light')}
            className={`flex items-center gap-2 px-4 py-2 rounded-lg border text-xs font-semibold transition ${
              theme === 'light'
                ? 'bg-blue-600/20 text-blue-400 border-blue-500/40 shadow-sm'
                : 'bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200'
            }`}
          >
            <Sun className="w-4 h-4 text-amber-400" />
            <span>Light Mode (Daylight Clean)</span>
          </button>
        </div>
      </div>

      {/* System Defaults */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
        <h4 className="text-sm font-semibold text-slate-200">Processing & ML Defaults</h4>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs font-mono">
          <div className="p-3 bg-slate-950 border border-slate-800 rounded-lg">
            <span className="text-slate-500 font-sans block mb-1">Max Upload Limit:</span>
            <span className="text-slate-200 font-bold">{settingsData?.max_upload_size_mb || 50} MB</span>
          </div>

          <div className="p-3 bg-slate-950 border border-slate-800 rounded-lg">
            <span className="text-slate-500 font-sans block mb-1">TF-IDF Max Vocabulary:</span>
            <span className="text-slate-200 font-bold">{settingsData?.ml_defaults?.tfidf_max_features || 1000} terms</span>
          </div>

          <div className="p-3 bg-slate-950 border border-slate-800 rounded-lg">
            <span className="text-slate-500 font-sans block mb-1">Default K-Means Clusters:</span>
            <span className="text-slate-200 font-bold">{settingsData?.ml_defaults?.kmeans_clusters || 5}</span>
          </div>

          <div className="p-3 bg-slate-950 border border-slate-800 rounded-lg">
            <span className="text-slate-500 font-sans block mb-1">Default DBSCAN Epsilon:</span>
            <span className="text-slate-200 font-bold">{settingsData?.ml_defaults?.dbscan_eps || 0.35} (Cosine)</span>
          </div>

          <div className="p-3 bg-slate-950 border border-slate-800 rounded-lg">
            <span className="text-slate-500 font-sans block mb-1">Default Contamination:</span>
            <span className="text-slate-200 font-bold">{((settingsData?.ml_defaults?.isolation_contamination || 0.05) * 100).toFixed(0)}%</span>
          </div>

          <div className="p-3 bg-slate-950 border border-slate-800 rounded-lg">
            <span className="text-slate-500 font-sans block mb-1">Default LOF Neighbors:</span>
            <span className="text-slate-200 font-bold">{settingsData?.ml_defaults?.lof_neighbors || 20}</span>
          </div>
        </div>
      </div>

      {/* System Diagnostics & Runtime Integrity (Phase 34) */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h4 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
              <Activity className="w-4 h-4 text-blue-400" />
              <span>System Diagnostics & Runtime Integrity</span>
            </h4>
            <p className="text-xs text-slate-400">
              Live runtime handshake, schema verification, storage writeability, and worker health.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={handleRunDiagnostics}
              disabled={runningDiag}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-xs font-semibold transition disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${runningDiag ? 'animate-spin' : ''}`} />
              <span>{runningDiag ? 'Probing Runtime...' : 'Run Diagnostics'}</span>
            </button>
            <button
              onClick={handleExportDiagnostics}
              disabled={!diagnosticsData}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 rounded-lg text-xs font-semibold transition disabled:opacity-40"
            >
              <Download className="w-3.5 h-3.5 text-slate-400" />
              <span>Export JSON</span>
            </button>
          </div>
        </div>

        {diagnosticsData && (
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3 text-xs font-mono">
            <div className="p-3 bg-slate-950 border border-slate-800 rounded-lg">
              <span className="text-slate-500 font-sans block mb-1">Release Version:</span>
              <span className="text-white font-bold">{diagnosticsData.release_version}</span>
              <span className="text-[10px] text-slate-500 block mt-0.5 truncate">{diagnosticsData.build_id}</span>
            </div>

            <div className="p-3 bg-slate-950 border border-slate-800 rounded-lg">
              <span className="text-slate-500 font-sans block mb-1">System Health:</span>
              <span className="text-emerald-400 font-bold flex items-center gap-1">
                <CheckCircle className="w-3.5 h-3.5" /> {diagnosticsData.system_status}
              </span>
              <span className="text-[10px] text-slate-500 block mt-0.5">Database: {diagnosticsData.probes?.database?.status || 'HEALTHY'}</span>
            </div>

            <div className="p-3 bg-slate-950 border border-slate-800 rounded-lg">
              <span className="text-slate-500 font-sans block mb-1">Storage Storage:</span>
              <span className="text-white font-bold">{diagnosticsData.probes?.storage?.status || 'HEALTHY'}</span>
              <span className="text-[10px] text-slate-500 block mt-0.5">Writable: {String(diagnosticsData.probes?.storage?.writeable)}</span>
            </div>

            <div className="p-3 bg-slate-950 border border-slate-800 rounded-lg">
              <span className="text-slate-500 font-sans block mb-1">Worker Engine:</span>
              <span className="text-white font-bold">{diagnosticsData.probes?.worker?.status || 'ACTIVE'}</span>
              <span className="text-[10px] text-slate-500 block mt-0.5">Active Jobs: {diagnosticsData.probes?.worker?.active_jobs ?? 0}</span>
            </div>
          </div>
        )}
      </div>

      {/* Software Architecture & Syllabus Alignment */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
        <h4 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
          <ShieldCheck className="w-4 h-4 text-emerald-400" />
          <span>Academic & Architecture Specifications</span>
        </h4>

        <div className="text-xs text-slate-300 space-y-2 leading-relaxed font-sans">
          <p>
            <strong>INT396 Unsupervised Learning Alignment:</strong> Platform demonstrates full coverage of Course Units I through VI including Cosine & Euclidean similarity spaces, K-Means clustering, DBSCAN noise segregation, Hierarchical agglomeration, TruncatedSVD and t-SNE projections, Isolation Forest, Local Outlier Factor density modeling, and Silhouette / Davies-Bouldin internal validation.
          </p>
          <p>
            <strong>Storage & Scalability:</strong> SQLite local persistence with SQLAlchemy 2.0 ORM and Alembic migrations. Direct zero-copy CSR sparse matrix vectorization prevents O(N²) RAM exhaustion during TF-IDF tokenization.
          </p>
        </div>
      </div>
    </div>
  );
};
