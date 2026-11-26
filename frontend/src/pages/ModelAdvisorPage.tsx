import React, { useState, useEffect } from 'react';
import {
  Compass,
  Cpu,
  Layers,
  Database,
  BarChart3,
  CheckCircle2,
  AlertTriangle,
  Info,
  RefreshCw,
  Terminal,
  Zap,
  ArrowRight
} from 'lucide-react';
import { api } from '../services/api';
import { Dataset } from '../types';

export const ModelAdvisorPage: React.FC = () => {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>('');
  const [customLogs, setCustomLogs] = useState<string>('');
  const [advisorData, setAdvisorData] = useState<any>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [analyzing, setAnalyzing] = useState<boolean>(false);
  const [notice, setNotice] = useState<string>('');

  useEffect(() => {
    loadDatasets();
  }, []);

  const loadDatasets = async () => {
    try {
      setLoading(true);
      const res = await api.getDatasets();
      const items: Dataset[] = (res as any).items || (Array.isArray(res) ? res : []);
      setDatasets(items);
      if (items.length > 0) {
        setSelectedDatasetId(items[0].id);
        runAnalysis(items[0].id, undefined);
      } else {
        runAnalysis(undefined, undefined);
      }
    } catch (err: any) {
      console.error('Failed to load datasets for advisor:', err);
      runAnalysis(undefined, undefined);
    } finally {
      setLoading(false);
    }
  };

  const runAnalysis = async (datasetId?: string, logs?: string[]) => {
    try {
      setAnalyzing(true);
      setNotice('');
      const res = await api.analyzeModelAdvisor(logs, datasetId);
      setAdvisorData(res);
      setNotice('Topology analysis complete. Algorithmic trade-offs updated.');
    } catch (err: any) {
      console.error('Advisor analysis failed:', err);
      setNotice('Analysis error: ' + (err.message || 'Could not compute advisor topology'));
    } finally {
      setAnalyzing(false);
    }
  };

  const handleDatasetChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const dId = e.target.value;
    setSelectedDatasetId(dId);
    runAnalysis(dId, undefined);
  };

  const handleCustomLogAnalysis = () => {
    const lines = customLogs.split('\n').map(l => l.trim()).filter(l => l.length > 0);
    if (lines.length === 0) {
      setNotice('Please enter at least 1 log message for custom analysis.');
      return;
    }
    runAnalysis(undefined, lines);
  };

  return (
    <div className="p-6 space-y-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 border-b border-gray-800 pb-5">
        <div>
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-blue-500/10 border border-blue-500/30 rounded-xl">
              <Compass className="w-6 h-6 text-blue-400" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-white tracking-tight">Model Advisor & Algorithmic Complexity Studio</h1>
              <p className="text-sm text-gray-400">
                Topology-driven unsupervised algorithm recommendation with asymptotic complexity guarantees
              </p>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <select
            value={selectedDatasetId}
            onChange={handleDatasetChange}
            disabled={analyzing}
            className="bg-gray-800 border border-gray-700 text-sm text-gray-200 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="">-- Active / Live Buffer --</option>
            {datasets.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name} ({d.total_lines || d.parsed_count || 0} events)
              </option>
            ))}
          </select>

          <button
            onClick={() => runAnalysis(selectedDatasetId || undefined, undefined)}
            disabled={analyzing}
            className="flex items-center gap-2 px-3 py-2 bg-blue-600 hover:bg-blue-500 disabled:bg-gray-700 text-white rounded-lg text-sm font-medium transition"
          >
            <RefreshCw className={`w-4 h-4 ${analyzing ? 'animate-spin' : ''}`} />
            Re-Analyze
          </button>
        </div>
      </div>

      {notice && (
        <div className="p-3 bg-gray-800/80 border border-gray-700 rounded-lg text-sm text-blue-300 flex items-center justify-between">
          <span>{notice}</span>
          <button onClick={() => setNotice('')} className="text-xs text-gray-400 hover:text-white">Dismiss</button>
        </div>
      )}

      {/* Dataset Topology Metrics */}
      {advisorData && advisorData.topology && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
          <div className="p-4 bg-gray-900 border border-gray-800 rounded-xl">
            <span className="text-xs font-semibold text-gray-400 uppercase tracking-wider">Sample Size (N)</span>
            <div className="text-2xl font-bold text-white mt-1">
              {advisorData.topology.sample_size?.toLocaleString() || 0}
            </div>
            <p className="text-xs text-gray-400 mt-1">Total analyzed instances</p>
          </div>

          <div className="p-4 bg-gray-900 border border-gray-800 rounded-xl">
            <span className="text-xs font-semibold text-gray-400 uppercase tracking-wider">Estimated Sparsity</span>
            <div className="text-2xl font-bold text-emerald-400 mt-1">
              {((advisorData.topology.sparsity || 0) * 100).toFixed(1)}%
            </div>
            <p className="text-xs text-gray-400 mt-1">TF-IDF zero-weight ratio</p>
          </div>

          <div className="p-4 bg-gray-900 border border-gray-800 rounded-xl">
            <span className="text-xs font-semibold text-gray-400 uppercase tracking-wider">Lexical Diversity</span>
            <div className="text-2xl font-bold text-cyan-400 mt-1">
              {((advisorData.topology.lexical_diversity || 0) * 100).toFixed(1)}%
            </div>
            <p className="text-xs text-gray-400 mt-1">Unique token vocabulary ratio</p>
          </div>

          <div className="p-4 bg-gray-900 border border-gray-800 rounded-xl">
            <span className="text-xs font-semibold text-gray-400 uppercase tracking-wider">Noise Ratio</span>
            <div className="text-2xl font-bold text-amber-400 mt-1">
              {((advisorData.topology.noise_ratio || 0) * 100).toFixed(1)}%
            </div>
            <p className="text-xs text-gray-400 mt-1">Singleton template events</p>
          </div>

          <div className="p-4 bg-gray-900 border border-gray-800 rounded-xl">
            <span className="text-xs font-semibold text-gray-400 uppercase tracking-wider">Density Mode</span>
            <div className="text-2xl font-bold text-purple-400 mt-1 capitalize">
              {advisorData.topology.density_mode || 'Sparse'}
            </div>
            <p className="text-xs text-gray-400 mt-1">Manifold representation</p>
          </div>
        </div>
      )}

      {/* Main Recommendation Cards */}
      {advisorData && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {/* Clustering Recommendation */}
          <div className="p-5 bg-gray-900/90 border border-gray-800 rounded-2xl relative overflow-hidden">
            <div className="absolute top-0 right-0 w-32 h-32 bg-blue-500/5 rounded-full blur-2xl pointer-events-none" />
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <Layers className="w-5 h-5 text-blue-400" />
                <h3 className="font-semibold text-white">Recommended Clustering Model</h3>
              </div>
              <span className="px-2.5 py-1 bg-blue-500/10 border border-blue-500/30 text-blue-400 text-xs font-mono font-medium rounded-md">
                Confidence: {Math.round((advisorData.clustering?.confidence || 0.9) * 100)}%
              </span>
            </div>

            <div className="space-y-4">
              <div>
                <span className="text-xs text-gray-400 uppercase">Primary Recommendation</span>
                <div className="text-xl font-bold text-blue-300 mt-0.5">
                  {advisorData.clustering?.algorithm || 'MiniBatch K-Means'}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3 p-3 bg-gray-950/60 rounded-xl border border-gray-800/80 font-mono text-xs">
                <div>
                  <span className="text-gray-400">Time Complexity:</span>
                  <div className="text-emerald-400 font-bold mt-0.5">
                    {advisorData.clustering?.time_complexity || 'O(B · K · I · D)'}
                  </div>
                </div>
                <div>
                  <span className="text-gray-400">Space Complexity:</span>
                  <div className="text-cyan-400 font-bold mt-0.5">
                    {advisorData.clustering?.space_complexity || 'O(B · D)'}
                  </div>
                </div>
              </div>

              <div>
                <span className="text-xs text-gray-400 uppercase">Architectural Justification</span>
                <p className="text-sm text-gray-300 mt-1 leading-relaxed">
                  {advisorData.clustering?.rationale ||
                    'Optimized for large-scale enterprise log streams with high sparse token dimensionality.'}
                </p>
              </div>

              {advisorData.clustering?.hyperparameters && (
                <div className="pt-2 border-t border-gray-800">
                  <span className="text-xs text-gray-400 font-medium">Optimal Hyperparameters:</span>
                  <div className="flex flex-wrap gap-2 mt-1.5">
                    {Object.entries(advisorData.clustering.hyperparameters).map(([k, v]) => (
                      <span key={k} className="px-2 py-0.5 bg-gray-800 text-gray-300 text-xs rounded border border-gray-700 font-mono">
                        {k}: {String(v)}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Anomaly Detection Recommendation */}
          <div className="p-5 bg-gray-900/90 border border-gray-800 rounded-2xl relative overflow-hidden">
            <div className="absolute top-0 right-0 w-32 h-32 bg-amber-500/5 rounded-full blur-2xl pointer-events-none" />
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <AlertTriangle className="w-5 h-5 text-amber-400" />
                <h3 className="font-semibold text-white">Recommended Anomaly Detector</h3>
              </div>
              <span className="px-2.5 py-1 bg-amber-500/10 border border-amber-500/30 text-amber-400 text-xs font-mono font-medium rounded-md">
                Confidence: {Math.round((advisorData.anomaly?.confidence || 0.88) * 100)}%
              </span>
            </div>

            <div className="space-y-4">
              <div>
                <span className="text-xs text-gray-400 uppercase">Primary Recommendation</span>
                <div className="text-xl font-bold text-amber-300 mt-0.5">
                  {advisorData.anomaly?.algorithm || 'Isolation Forest'}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3 p-3 bg-gray-950/60 rounded-xl border border-gray-800/80 font-mono text-xs">
                <div>
                  <span className="text-gray-400">Time Complexity:</span>
                  <div className="text-emerald-400 font-bold mt-0.5">
                    {advisorData.anomaly?.time_complexity || 'O(T · N · log S)'}
                  </div>
                </div>
                <div>
                  <span className="text-gray-400">Space Complexity:</span>
                  <div className="text-cyan-400 font-bold mt-0.5">
                    {advisorData.anomaly?.space_complexity || 'O(T · S)'}
                  </div>
                </div>
              </div>

              <div>
                <span className="text-xs text-gray-400 uppercase">Architectural Justification</span>
                <p className="text-sm text-gray-300 mt-1 leading-relaxed">
                  {advisorData.anomaly?.rationale ||
                    'Isolates anomalous log trajectories via recursive random partitioning without requiring dense pairwise distance matrices.'}
                </p>
              </div>

              {advisorData.anomaly?.hyperparameters && (
                <div className="pt-2 border-t border-gray-800">
                  <span className="text-xs text-gray-400 font-medium">Optimal Hyperparameters:</span>
                  <div className="flex flex-wrap gap-2 mt-1.5">
                    {Object.entries(advisorData.anomaly.hyperparameters).map(([k, v]) => (
                      <span key={k} className="px-2 py-0.5 bg-gray-800 text-gray-300 text-xs rounded border border-gray-700 font-mono">
                        {k}: {String(v)}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Asymptotic Complexity Comparison Matrix */}
      <div className="p-5 bg-gray-900 border border-gray-800 rounded-2xl space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Cpu className="w-5 h-5 text-purple-400" />
            <h3 className="font-semibold text-white">Asymptotic Computational Complexity & Scalability Matrix</h3>
          </div>
          <span className="text-xs text-gray-400">Theoretical vs Empirical Runtime Limits</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-gray-800 text-gray-400 font-mono bg-gray-950/40">
                <th className="py-2.5 px-3">Algorithm</th>
                <th className="py-2.5 px-3">Category</th>
                <th className="py-2.5 px-3">Time Complexity</th>
                <th className="py-2.5 px-3">Space Complexity</th>
                <th className="py-2.5 px-3">Scale Limit (N)</th>
                <th className="py-2.5 px-3">Primary Use-Case</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800/60 font-mono">
              <tr className="hover:bg-gray-800/30">
                <td className="py-2.5 px-3 font-bold text-white">K-Means</td>
                <td className="py-2.5 px-3 text-blue-400">Clustering</td>
                <td className="py-2.5 px-3 text-emerald-400">O(N · K · I · D)</td>
                <td className="py-2.5 px-3 text-cyan-400">O(N · D)</td>
                <td className="py-2.5 px-3 text-gray-300">100k - 500k</td>
                <td className="py-2.5 px-3 text-gray-400 font-sans">Spherical clusters, known K, medium volume</td>
              </tr>
              <tr className="hover:bg-gray-800/30 bg-blue-500/5">
                <td className="py-2.5 px-3 font-bold text-blue-300">MiniBatch K-Means</td>
                <td className="py-2.5 px-3 text-blue-400">Clustering</td>
                <td className="py-2.5 px-3 text-emerald-400">O(B · K · I · D)</td>
                <td className="py-2.5 px-3 text-cyan-400">O(B · D)</td>
                <td className="py-2.5 px-3 text-emerald-300">&gt; 1,000,000</td>
                <td className="py-2.5 px-3 text-gray-400 font-sans">High-throughput streaming, memory constrained</td>
              </tr>
              <tr className="hover:bg-gray-800/30">
                <td className="py-2.5 px-3 font-bold text-white">DBSCAN</td>
                <td className="py-2.5 px-3 text-blue-400">Clustering</td>
                <td className="py-2.5 px-3 text-amber-400">O(N² · D) or O(N log N)</td>
                <td className="py-2.5 px-3 text-cyan-400">O(N)</td>
                <td className="py-2.5 px-3 text-amber-300">10k - 50k</td>
                <td className="py-2.5 px-3 text-gray-400 font-sans">Arbitrary shape clusters, explicit noise isolation</td>
              </tr>
              <tr className="hover:bg-gray-800/30">
                <td className="py-2.5 px-3 font-bold text-white">Hierarchical / Agglomerative</td>
                <td className="py-2.5 px-3 text-blue-400">Clustering</td>
                <td className="py-2.5 px-3 text-rose-400">O(N³ · D) or O(N² log N)</td>
                <td className="py-2.5 px-3 text-rose-400">O(N²)</td>
                <td className="py-2.5 px-3 text-rose-300">&lt; 5,000</td>
                <td className="py-2.5 px-3 text-gray-400 font-sans">Taxonomic dendrograms, small diagnostic samples</td>
              </tr>
              <tr className="hover:bg-gray-800/30 bg-amber-500/5">
                <td className="py-2.5 px-3 font-bold text-amber-300">Isolation Forest</td>
                <td className="py-2.5 px-3 text-amber-400">Anomaly Detection</td>
                <td className="py-2.5 px-3 text-emerald-400">O(T · N · log S)</td>
                <td className="py-2.5 px-3 text-cyan-400">O(T · S)</td>
                <td className="py-2.5 px-3 text-emerald-300">&gt; 500,000</td>
                <td className="py-2.5 px-3 text-gray-400 font-sans">High-dimensional sparse text vectors, low false-positive</td>
              </tr>
              <tr className="hover:bg-gray-800/30">
                <td className="py-2.5 px-3 font-bold text-white">Local Outlier Factor (LOF)</td>
                <td className="py-2.5 px-3 text-amber-400">Anomaly Detection</td>
                <td className="py-2.5 px-3 text-rose-400">O(N² · D)</td>
                <td className="py-2.5 px-3 text-rose-400">O(N²)</td>
                <td className="py-2.5 px-3 text-amber-300">&lt; 20,000</td>
                <td className="py-2.5 px-3 text-gray-400 font-sans">Density-varying multi-modal distributions</td>
              </tr>
              <tr className="hover:bg-gray-800/30">
                <td className="py-2.5 px-3 font-bold text-white">Truncated SVD / PCA</td>
                <td className="py-2.5 px-3 text-purple-400">Reduction</td>
                <td className="py-2.5 px-3 text-emerald-400">O(N · D · d)</td>
                <td className="py-2.5 px-3 text-cyan-400">O(N · d)</td>
                <td className="py-2.5 px-3 text-emerald-300">&gt; 1,000,000</td>
                <td className="py-2.5 px-3 text-gray-400 font-sans">Sparse-preserving projection, linear subspace</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      {/* Interactive Custom Log Topology Inspector */}
      <div className="p-5 bg-gray-900 border border-gray-800 rounded-2xl space-y-4">
        <div className="flex items-center gap-2">
          <Terminal className="w-5 h-5 text-emerald-400" />
          <h3 className="font-semibold text-white">Interactive Custom Log Topology Inspector</h3>
        </div>
        <p className="text-xs text-gray-400">
          Paste proprietary or ad-hoc log excerpts below to analyze vocabulary sparsity, singleton distribution, and obtain instant algorithmic recommendations.
        </p>

        <textarea
          rows={5}
          value={customLogs}
          onChange={(e) => setCustomLogs(e.target.value)}
          placeholder={`2026-11-26 10:14:02 auth-service ERROR [AUTH-001] token validation failure: signature mismatch\n2026-11-26 10:14:03 db-service CRITICAL [DB-POOL-99] pool exhausted active=50 idle=0 wait_ms=4500\n2026-11-26 10:14:05 payment-service WARN [PAY-TIMEOUT] upstream gateway latency 3200ms exceeds 2000ms threshold`}
          className="w-full bg-gray-950 border border-gray-800 rounded-xl p-3 text-xs font-mono text-gray-200 focus:outline-none focus:ring-1 focus:ring-emerald-500"
        />

        <div className="flex justify-end">
          <button
            onClick={handleCustomLogAnalysis}
            disabled={analyzing}
            className="flex items-center gap-2 px-4 py-2 bg-emerald-600 hover:bg-emerald-500 disabled:bg-gray-700 text-white text-xs font-semibold rounded-lg transition"
          >
            <Zap className="w-4 h-4" />
            Analyze Custom Topology
          </button>
        </div>
      </div>
    </div>
  );
};

export default ModelAdvisorPage;
