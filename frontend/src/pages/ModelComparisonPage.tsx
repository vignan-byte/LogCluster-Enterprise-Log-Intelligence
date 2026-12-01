import React, { useState, useEffect } from 'react';
import { api } from '../services/api';
import { ComparisonMatrix, ExperimentItem } from '../types';
import { GitCompare, Play, Sparkles, AlertCircle, Clock, Check, BarChart2, CheckCircle2 } from 'lucide-react';

interface ModelComparisonPageProps {
  activeDatasetId: string;
}

export const ModelComparisonPage: React.FC<ModelComparisonPageProps> = ({ activeDatasetId }) => {
  const [matrix, setMatrix] = useState<ComparisonMatrix | null>(null);
  const [isRunningAll, setIsRunningAll] = useState<boolean>(false);
  const [statusMsg, setStatusMsg] = useState<string>('');
  const [activatingId, setActivatingId] = useState<string | null>(null);

  const loadMatrix = () => {
    if (!activeDatasetId) return;
    api.getExperimentMatrix(activeDatasetId)
      .then(setMatrix)
      .catch(console.error);
  };

  useEffect(() => {
    loadMatrix();
  }, [activeDatasetId]);

  const handleRunFullBenchmarkSuite = async () => {
    if (!activeDatasetId) return;
    setIsRunningAll(true);
    setStatusMsg('Running comprehensive benchmark suite across all ML algorithms...');

    try {
      // 1. K-Means
      setStatusMsg('1/7 Running K-Means (k=5)...');
      await api.runClustering(activeDatasetId, { algorithm: 'kmeans', n_clusters: 5, random_state: 42 });

      // 2. MiniBatch K-Means
      setStatusMsg('2/7 Running MiniBatch K-Means (k=5, batch=1024)...');
      await api.runClustering(activeDatasetId, { algorithm: 'minibatch_kmeans', n_clusters: 5, batch_size: 1024, random_state: 42 });

      // 3. K-Medoids
      setStatusMsg('3/7 Running K-Medoids (k=5, cosine PAM exemplars)...');
      await api.runClustering(activeDatasetId, { algorithm: 'kmedoids', n_clusters: 5, random_state: 42 });

      // 4. DBSCAN
      setStatusMsg('4/7 Running DBSCAN (eps=0.35, min_samples=3)...');
      await api.runClustering(activeDatasetId, { algorithm: 'dbscan', eps: 0.35, min_samples: 3 });

      // 5. Hierarchical
      setStatusMsg('5/7 Running Hierarchical Agglomerative (average linkage, k=5)...');
      await api.runClustering(activeDatasetId, { algorithm: 'hierarchical', n_clusters: 5, linkage: 'average' });

      // 6. Isolation Forest
      setStatusMsg('6/7 Running Isolation Forest (contamination=0.05)...');
      await api.runAnomalyDetection(activeDatasetId, { algorithm: 'isolation_forest', contamination: 0.05, random_state: 42 });

      // 7. LOF
      setStatusMsg('7/7 Running Local Outlier Factor (k=20, contamination=0.05)...');
      await api.runAnomalyDetection(activeDatasetId, { algorithm: 'lof', n_neighbors: 20, contamination: 0.05 });

      setStatusMsg('Benchmark complete! All algorithms evaluated and versioned.');
      loadMatrix();
    } catch (err: any) {
      setStatusMsg(`Benchmark failed: ${err.message}`);
    } finally {
      setIsRunningAll(false);
    }
  };

  const handleActivateExperiment = async (expId: string) => {
    if (!activeDatasetId) return;
    setActivatingId(expId);
    try {
      await api.activateExperiment(activeDatasetId, expId);
      setStatusMsg(`Activated experiment ${expId.slice(0, 8)}... Active view updated.`);
      loadMatrix();
    } catch (err: any) {
      alert(`Activation failed: ${err.message}`);
    } finally {
      setActivatingId(null);
    }
  };

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-5">
        <div>
          <h1 className="text-xl font-bold text-slate-100 tracking-tight flex items-center gap-2">
            <GitCompare className="w-5 h-5 text-indigo-400" />
            <span>Model Comparison &amp; Versioned Experiments</span>
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Empirically evaluate unsupervised clustering and anomaly detection algorithms on identical feature representations with non-destructive version switching.
          </p>
        </div>

        <button
          onClick={handleRunFullBenchmarkSuite}
          disabled={isRunningAll}
          className="bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-xs font-semibold px-4 py-2 rounded-lg flex items-center gap-2 transition shadow-sm"
        >
          <Sparkles className="w-3.5 h-3.5" />
          <span>{isRunningAll ? 'Running Benchmark Suite...' : 'Run Full Benchmark (All 7 Models)'}</span>
        </button>
      </div>

      {statusMsg && (
        <div className="bg-indigo-950/40 border border-indigo-900/40 text-indigo-300 text-xs p-3 rounded-lg flex items-center gap-2">
          <Clock className="w-4 h-4 shrink-0 text-indigo-400" />
          <span>{statusMsg}</span>
        </div>
      )}

      {/* Model Comparison Table */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden shadow-sm">
        <div className="p-4 border-b border-slate-800 flex items-center justify-between">
          <div>
            <h4 className="text-sm font-semibold text-slate-100">Live Experiment Comparison & Activation Matrix</h4>
            <p className="text-xs text-slate-400 mt-0.5">
              Historical runs persist independently. Switch active partitions without re-running models.
            </p>
          </div>
          <span className="text-xs bg-slate-800 border border-slate-700 px-2.5 py-1 rounded text-slate-300 font-mono">
            {matrix?.experiments.length || 0} Runs Stored
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="bg-slate-950 border-b border-slate-800 text-slate-400 uppercase font-semibold text-[10px] tracking-wider">
                <th className="py-3 px-3">State</th>
                <th className="py-3 px-3">Algorithm</th>
                <th className="py-3 px-3">Task Type</th>
                <th className="py-3 px-3">Discovered Clusters / Flagged</th>
                <th className="py-3 px-3">Silhouette</th>
                <th className="py-3 px-3">Davies-Bouldin</th>
                <th className="py-3 px-3">Calinski-Harabasz</th>
                <th className="py-3 px-3">Coverage</th>
                <th className="py-3 px-3">Execution Time</th>
                <th className="py-3 px-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 font-mono text-[11px]">
              {!matrix || matrix.experiments.length === 0 ? (
                <tr>
                  <td colSpan={10} className="py-12 text-center text-slate-500 font-sans">
                    No experiments logged yet. Click "Run Full Benchmark" to test and compare models.
                  </td>
                </tr>
              ) : (
                matrix.experiments.map((exp) => (
                  <tr key={exp.experiment_id} className="hover:bg-slate-800/40 font-mono">
                    <td className="py-2.5 px-3">
                      {exp.is_active ? (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-sans font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                          <CheckCircle2 className="w-3 h-3" />
                          ACTIVE
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded text-[10px] font-sans font-medium bg-slate-800 text-slate-400">
                          HISTORICAL
                        </span>
                      )}
                    </td>
                    <td className="py-2.5 px-3 font-bold text-slate-200">
                      {exp.algorithm}
                    </td>
                    <td className="py-2.5 px-3">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-sans font-semibold ${
                        exp.task_type === 'CLUSTERING' ? 'bg-blue-950 text-blue-300 border border-blue-800' : 'bg-rose-950 text-rose-300 border border-rose-800'
                      }`}>
                        {exp.task_type}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-slate-300">
                      {exp.task_type === 'CLUSTERING'
                        ? `${exp.metrics.n_clusters ?? '—'} (Noise: ${exp.metrics.noise_percentage ?? 0}%)`
                        : `${exp.metrics.anomalies_detected ?? '—'} (${exp.metrics.anomaly_percentage ?? 0}%)`}
                    </td>
                    <td className="py-2.5 px-3 text-blue-400">
                      {exp.metrics.silhouette_score !== null && exp.metrics.silhouette_score !== undefined
                        ? exp.metrics.silhouette_score.toFixed(4)
                        : '—'}
                    </td>
                    <td className="py-2.5 px-3 text-emerald-400">
                      {exp.metrics.davies_bouldin_index !== null && exp.metrics.davies_bouldin_index !== undefined
                        ? exp.metrics.davies_bouldin_index.toFixed(4)
                        : '—'}
                    </td>
                    <td className="py-2.5 px-3 text-indigo-400">
                      {exp.metrics.calinski_harabasz_index !== null && exp.metrics.calinski_harabasz_index !== undefined
                        ? exp.metrics.calinski_harabasz_index.toFixed(1)
                        : '—'}
                    </td>
                    <td className="py-2.5 px-3 text-slate-400">
                      {exp.evaluated_samples || exp.sample_size}/{exp.sample_size}
                      {exp.is_approximate && <span className="text-amber-400 ml-1 text-[10px]">(approx)</span>}
                    </td>
                    <td className="py-2.5 px-3 text-slate-400">
                      {exp.execution_time_ms.toFixed(1)} ms
                    </td>
                    <td className="py-2.5 px-3 text-right font-sans">
                      {!exp.is_active && (
                        <button
                          onClick={() => handleActivateExperiment(exp.experiment_id)}
                          disabled={activatingId === exp.experiment_id}
                          className="text-[11px] font-semibold text-blue-400 hover:text-blue-300 border border-blue-500/30 hover:bg-blue-600/20 px-2 py-0.5 rounded transition"
                        >
                          {activatingId === exp.experiment_id ? 'Activating...' : 'Activate'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Model Profiles & Technical Architecture */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-2">
          <h5 className="font-semibold text-slate-200">K-Means & MiniBatch K-Means</h5>
          <p className="text-slate-400 leading-relaxed">
            Fast convergence for large scale logs ($O(k \cdot n \cdot d)$). MiniBatch processes small random slices, drastically lowering memory overhead while maintaining partition quality.
          </p>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-2">
          <h5 className="font-semibold text-slate-200">K-Medoids PAM Exemplars</h5>
          <p className="text-slate-400 leading-relaxed">
            Selects actual representative log events as cluster centers rather than synthetic centroids. Uses cosine distance for maximum interpretability.
          </p>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-2">
          <h5 className="font-semibold text-slate-200">DBSCAN Density Diagnostics</h5>
          <p className="text-slate-400 leading-relaxed">
            Discovers non-spherical clusters of arbitrary geometry and isolates true noise points. Epsilon calibrated via $k$-distance knee point detection.
          </p>
        </div>
      </div>
    </div>
  );
};
