import React, { useState, useEffect, useRef } from 'react';
import { api } from '../services/api';
import { ClusteringResult, ClusterSummary, VisualizationPoint, ElbowCurve, KDistanceCurve } from '../types';
import { ScatterPlot2D } from '../components/ScatterPlot2D';
import { BackgroundJobBanner } from '../components/BackgroundJobBanner';
import { BackgroundJobState, pollJobUntilTerminal } from '../utils/jobPoller';
import { Network, Play, Settings2, BarChart2, CheckCircle, Info, Hash, Activity, Compass, GitMerge, Sliders, X } from 'lucide-react';
import { ResponsiveContainer, BarChart, Bar, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts';

interface ClusterIntelligencePageProps {
  activeDatasetId: string;
}

export const ClusterIntelligencePage: React.FC<ClusterIntelligencePageProps> = ({ activeDatasetId }) => {
  const [clusteringResult, setClusteringResult] = useState<ClusteringResult | null>(null);
  const [vizPoints, setVizPoints] = useState<VisualizationPoint[]>([]);
  const [isRunning, setIsRunning] = useState<boolean>(false);
  const [statusMsg, setStatusMsg] = useState<string>('');
  const [activeJob, setActiveJob] = useState<BackgroundJobState | null>(null);
  const pollAbortRef = useRef<AbortController | null>(null);

  // Form config
  const [algorithm, setAlgorithm] = useState<string>('kmeans');
  const [featureType, setFeatureType] = useState<string>('word_tfidf');
  const [nClusters, setNClusters] = useState<number>(5);
  const [eps, setEps] = useState<number>(0.35);
  const [minSamples, setMinSamples] = useState<number>(3);
  const [approximate, setApproximate] = useState<boolean>(false);
  const [linkage, setLinkage] = useState<string>('average');
  const [sampleLimit, setSampleLimit] = useState<number>(10000);

  // Diagnostic states
  const [elbowData, setElbowData] = useState<ElbowCurve | null>(null);
  const [kDistData, setKDistData] = useState<KDistanceCurve | null>(null);
  const [isComputingDiagnostics, setIsComputingDiagnostics] = useState<boolean>(false);
  const [showDiagnosticModal, setShowDiagnosticModal] = useState<'elbow' | 'kdist' | 'dendrogram' | null>(null);

  const loadData = () => {
    if (!activeDatasetId) return;
    api.getLatestClustering(activeDatasetId)
      .then((data) => {
        if (data.status === 'ready') {
          setClusteringResult({
            dataset_id: activeDatasetId,
            experiment_id: data.experiment_id,
            algorithm: data.algorithm,
            n_clusters: data.cluster_summaries.length,
            evaluated_samples: data.evaluated_samples,
            total_samples: data.sample_size,
            sampling_ratio: data.sampling_ratio,
            is_approximate: data.is_approximate,
            noise_count: data.metrics?.noise_count || 0,
            noise_percentage: data.metrics?.noise_percentage || 0,
            silhouette_score: data.metrics?.silhouette_score,
            davies_bouldin_index: data.metrics?.davies_bouldin_index,
            calinski_harabasz_index: data.metrics?.calinski_harabasz_index,
            stability_score: data.metrics?.stability_score,
            execution_time_ms: data.execution_time_ms || 0,
            cluster_summaries: data.cluster_summaries,
          });
        }
      })
      .catch(console.error);

    api.getVisualization(activeDatasetId)
      .then((res) => setVizPoints(res.points))
      .catch(console.error);
  };

  useEffect(() => {
    if (pollAbortRef.current) {
      pollAbortRef.current.abort();
      pollAbortRef.current = null;
    }
    setActiveJob(null);
    setStatusMsg('');
    setIsRunning(false);
    loadData();
    return () => {
      if (pollAbortRef.current) {
        pollAbortRef.current.abort();
      }
    };
  }, [activeDatasetId]);

  const trackBackgroundClusteringJob = async (jobId: string) => {
    if (pollAbortRef.current) pollAbortRef.current.abort();
    const controller = new AbortController();
    pollAbortRef.current = controller;

    setIsRunning(true);
    try {
      const terminal = await pollJobUntilTerminal({
        jobId,
        signal: controller.signal,
        onUpdate: (job) => setActiveJob(job),
      });

      if (terminal.status === 'COMPLETED') {
        await Promise.all([
          api.getLatestClustering(activeDatasetId).then((data) => {
            if (data.status === 'ready') {
              setClusteringResult({
                dataset_id: activeDatasetId,
                experiment_id: data.experiment_id,
                algorithm: data.algorithm,
                n_clusters: data.cluster_summaries.length,
                evaluated_samples: data.evaluated_samples,
                total_samples: data.sample_size,
                sampling_ratio: data.sampling_ratio,
                is_approximate: data.is_approximate,
                noise_count: data.metrics?.noise_count || 0,
                noise_percentage: data.metrics?.noise_percentage || 0,
                silhouette_score: data.metrics?.silhouette_score,
                davies_bouldin_index: data.metrics?.davies_bouldin_index,
                calinski_harabasz_index: data.metrics?.calinski_harabasz_index,
                stability_score: data.metrics?.stability_score,
                execution_time_ms: data.execution_time_ms || 0,
                cluster_summaries: data.cluster_summaries,
              });
            }
          }),
          api.getVisualization(activeDatasetId).then((v) => setVizPoints(v.points)).catch(() => {}),
        ]);
        setStatusMsg(
          `Clustering completed in ${terminal.result?.execution_time_ms ?? 0} ms!`
        );
      } else if (terminal.status === 'FAILED') {
        setStatusMsg(`Clustering failed: ${terminal.error || terminal.message || 'Unknown error'}`);
      } else if (terminal.status === 'CANCELLED') {
        setStatusMsg('Clustering job was cancelled.');
      }
    } catch (err: any) {
      if (err?.name !== 'AbortError') {
        setStatusMsg(`Job tracking error: ${err.message}`);
      }
    } finally {
      setIsRunning(false);
    }
  };

  const handleRunClustering = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeDatasetId || isRunning) return;

    setIsRunning(true);
    setStatusMsg(`Submitting ${algorithm.toUpperCase()} clustering job...`);

    try {
      const queued = await api.runClustering(
        activeDatasetId,
        {
          algorithm,
          feature_type: featureType,
          n_clusters: nClusters,
          eps,
          min_samples: minSamples,
          approximate,
          linkage,
          sample_limit: sampleLimit,
          max_features: 1000,
          random_state: 42,
        },
        true
      );
      setActiveJob({
        job_id: queued.job_id,
        dataset_id: activeDatasetId,
        task_type: 'CLUSTERING',
        status: 'QUEUED',
        progress: 0,
        phase: 'Queued in job queue',
      });
      await trackBackgroundClusteringJob(queued.job_id);
    } catch (err: any) {
      setStatusMsg(`Submission failed: ${err.message}`);
      setIsRunning(false);
    }
  };

  const handleCancelActiveJob = async () => {
    if (!activeJob) return;
    try {
      await api.cancelJob(activeJob.job_id);
    } catch (err: any) {
      setStatusMsg(`Cancel error: ${err.message}`);
    }
  };

  const handleRetryActiveJob = async () => {
    if (!activeJob) return;
    try {
      const retried = await api.retryJob(activeJob.job_id);
      await trackBackgroundClusteringJob(retried.job_id);
    } catch (err: any) {
      setStatusMsg(`Retry error: ${err.message}`);
    }
  };

  const handleComputeElbow = async () => {
    if (!activeDatasetId) return;
    setIsComputingDiagnostics(true);
    try {
      const res = await api.getElbowCurve(activeDatasetId, 2, 8);
      setElbowData(res);
      setShowDiagnosticModal('elbow');
    } catch (err: any) {
      alert(`Elbow analysis failed: ${err.message}`);
    } finally {
      setIsComputingDiagnostics(false);
    }
  };

  const handleComputeKDist = async () => {
    if (!activeDatasetId) return;
    setIsComputingDiagnostics(true);
    try {
      const res = await api.getKDistanceCurve(activeDatasetId, 4);
      setKDistData(res);
      setShowDiagnosticModal('kdist');
    } catch (err: any) {
      alert(`K-Distance calculation failed: ${err.message}`);
    } finally {
      setIsComputingDiagnostics(false);
    }
  };

  const chartData = clusteringResult?.cluster_summaries.map((c) => ({
    name: `C-${c.cluster_id}`,
    size: c.size,
    pct: c.percentage,
  })) || [];

  return (
    <div className="space-y-6">
      {/* Page Title */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-5">
        <div>
          <h1 className="text-xl font-bold text-slate-100 tracking-tight flex items-center gap-2">
            <Network className="w-5 h-5 text-blue-400" />
            <span>Cluster Intelligence &amp; Feature Lab</span>
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Unsupervised log pattern grouping using K-Means, MiniBatch K-Means, K-Medoids, DBSCAN, or Hierarchical Agglomerative clustering.
          </p>
        </div>

        {/* Diagnostic Actions */}
        <div className="flex items-center gap-2">
          <button
            onClick={handleComputeElbow}
            disabled={isComputingDiagnostics}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-700 hover:border-slate-600 bg-slate-900 text-slate-300 text-xs font-medium hover:text-white transition"
          >
            <Compass className="w-3.5 h-3.5 text-blue-400" />
            <span>Elbow Diagnostic</span>
          </button>
          <button
            onClick={handleComputeKDist}
            disabled={isComputingDiagnostics}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-700 hover:border-slate-600 bg-slate-900 text-slate-300 text-xs font-medium hover:text-white transition"
          >
            <Sliders className="w-3.5 h-3.5 text-indigo-400" />
            <span>k-Distance (&epsilon;) Plot</span>
          </button>
          {clusteringResult?.dendrogram && (
            <button
              onClick={() => setShowDiagnosticModal('dendrogram')}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-purple-500/30 bg-purple-950/20 text-purple-300 text-xs font-medium hover:text-white transition"
            >
              <GitMerge className="w-3.5 h-3.5 text-purple-400" />
              <span>Dendrogram Tree</span>
            </button>
          )}
        </div>
      </div>

      {/* Model Execution Configuration Form */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow">
        <form onSubmit={handleRunClustering} className="space-y-4">
          <div className="flex items-center justify-between border-b border-slate-800 pb-3">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-200">
              <Settings2 className="w-4 h-4 text-blue-400" />
              <span>Hyperparameters & Feature Representation</span>
            </div>
            {clusteringResult?.is_approximate && (
              <span className="text-[11px] font-bold px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30">
                APPROXIMATE EVALUATION ({clusteringResult.evaluated_samples}/{clusteringResult.total_samples})
              </span>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 text-xs">
            {/* Algorithm */}
            <div className="space-y-1">
              <label className="font-medium text-slate-300">Algorithm</label>
              <select
                value={algorithm}
                onChange={(e) => {
                  const nextAlgo = e.target.value;
                  setAlgorithm(nextAlgo);
                  if ((nextAlgo === 'hierarchical' || nextAlgo === 'kmedoids') && sampleLimit > 1500) {
                    setSampleLimit(1500);
                  } else if (nextAlgo === 'dbscan' && sampleLimit > 5000) {
                    setSampleLimit(5000);
                  }
                }}
                className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-lg p-2 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              >
                <option value="kmeans">K-Means (k-means++)</option>
                <option value="minibatch_kmeans">MiniBatch K-Means (Fast Incremental)</option>
                <option value="kmedoids">K-Medoids (True Exemplars)</option>
                <option value="dbscan">DBSCAN (Density-based)</option>
                <option value="hierarchical">Hierarchical (Agglomerative)</option>
              </select>
            </div>

            {/* Feature Type */}
            <div className="space-y-1">
              <label className="font-medium text-slate-300">Feature Vectorizer</label>
              <select
                value={featureType}
                onChange={(e) => setFeatureType(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-lg p-2 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              >
                <option value="word_tfidf">Word TF-IDF (Lexical Tokens)</option>
                <option value="char_tfidf">Char n-grams (Sub-word 3-5)</option>
                <option value="template_tfidf">Template TF-IDF (Structural)</option>
              </select>
            </div>

            {/* K (for kmeans, minibatch, kmedoids & hierarchical) */}
            {(algorithm === 'kmeans' || algorithm === 'minibatch_kmeans' || algorithm === 'kmedoids' || algorithm === 'hierarchical') && (
              <div className="space-y-1">
                <label className="font-medium text-slate-300">Clusters (k)</label>
                <input
                  type="number"
                  min={2}
                  max={30}
                  value={nClusters}
                  onChange={(e) => setNClusters(Number(e.target.value))}
                  className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-lg p-2 focus:outline-none font-mono"
                />
              </div>
            )}

            {/* Epsilon (for DBSCAN) */}
            {algorithm === 'dbscan' && (
              <div className="space-y-1">
                <label className="font-medium text-slate-300">Epsilon (Distance &epsilon;)</label>
                <input
                  type="number"
                  step="0.05"
                  min="0.05"
                  max="1.5"
                  value={eps}
                  onChange={(e) => setEps(Number(e.target.value))}
                  className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-lg p-2 focus:outline-none font-mono"
                />
              </div>
            )}

            {/* Min Samples (for DBSCAN) */}
            {algorithm === 'dbscan' && (
              <div className="space-y-1">
                <label className="font-medium text-slate-300">MinPts</label>
                <input
                  type="number"
                  min={1}
                  max={50}
                  value={minSamples}
                  onChange={(e) => setMinSamples(Number(e.target.value))}
                  className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-lg p-2 focus:outline-none font-mono"
                />
              </div>
            )}

            {/* Linkage (for Hierarchical) */}
            {algorithm === 'hierarchical' && (
              <div className="space-y-1">
                <label className="font-medium text-slate-300">Linkage Criterion</label>
                <select
                  value={linkage}
                  onChange={(e) => setLinkage(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-lg p-2 focus:outline-none"
                >
                  <option value="average">Average Linkage (Cosine)</option>
                  <option value="complete">Complete Linkage (Cosine)</option>
                  <option value="single">Single Linkage (Cosine)</option>
                  <option value="ward">Ward Linkage (Euclidean)</option>
                </select>
              </div>
            )}

            {/* Approximate toggle (for DBSCAN) */}
            {algorithm === 'dbscan' && (
              <div className="space-y-1 flex flex-col justify-end">
                <label className="font-medium text-slate-300 flex items-center gap-2 cursor-pointer pt-2">
                  <input
                    type="checkbox"
                    checked={approximate}
                    onChange={(e) => setApproximate(e.target.checked)}
                    className="rounded bg-slate-950 border-slate-800 text-blue-600 focus:ring-0"
                  />
                  <span>Approximate Mode (KNN)</span>
                </label>
              </div>
            )}

            {/* Server-Enforced Sample Limit */}
            <div className="space-y-1">
              <div className="flex items-center justify-between">
                <label className="font-medium text-slate-300">Sample Limit</label>
                <span className="text-[10px] font-mono text-amber-400">
                  Max {algorithm === 'hierarchical' || algorithm === 'kmedoids' ? '1,500' : algorithm === 'dbscan' ? '5,000' : '20,000'}
                </span>
              </div>
              <input
                type="number"
                min={20}
                max={algorithm === 'hierarchical' || algorithm === 'kmedoids' ? 1500 : algorithm === 'dbscan' ? 5000 : 20000}
                value={sampleLimit}
                onChange={(e) => {
                  const maxAllowed = algorithm === 'hierarchical' || algorithm === 'kmedoids' ? 1500 : algorithm === 'dbscan' ? 5000 : 20000;
                  setSampleLimit(Math.min(maxAllowed, Math.max(20, Number(e.target.value) || 20)));
                }}
                className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-lg p-2 focus:outline-none font-mono"
              />
            </div>

            {/* Execute Button */}
            <div className="flex items-end">
              <button
                type="submit"
                disabled={isRunning}
                className="w-full bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white font-semibold py-2 px-4 rounded-lg flex items-center justify-center gap-2 transition shadow-sm"
              >
                <Play className="w-4 h-4 fill-current" />
                <span>{isRunning ? 'Running...' : 'Execute Model'}</span>
              </button>
            </div>
          </div>

          <BackgroundJobBanner
            job={activeJob}
            statusMessage={statusMsg}
            onCancel={handleCancelActiveJob}
            onRetry={handleRetryActiveJob}
          />
        </form>
      </div>

      {/* Metrics Bar */}
      {clusteringResult && (
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
            <span className="text-xs text-slate-400 font-semibold uppercase">Clusters</span>
            <p className="text-xl font-bold text-slate-100 mt-1">{clusteringResult.n_clusters}</p>
            <span className="text-[11px] text-slate-500">Noise: {clusteringResult.noise_count} ({clusteringResult.noise_percentage}%)</span>
          </div>

          <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
            <span className="text-xs text-slate-400 font-semibold uppercase">Silhouette</span>
            <p className="text-xl font-bold text-blue-400 mt-1">
              {clusteringResult.silhouette_score !== null && clusteringResult.silhouette_score !== undefined
                ? clusteringResult.silhouette_score.toFixed(4)
                : 'N/A'}
            </p>
            <span className="text-[11px] text-slate-500">-1.0 to +1.0 (dense)</span>
          </div>

          <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
            <span className="text-xs text-slate-400 font-semibold uppercase">Davies-Bouldin</span>
            <p className="text-xl font-bold text-emerald-400 mt-1">
              {clusteringResult.davies_bouldin_index !== null && clusteringResult.davies_bouldin_index !== undefined
                ? clusteringResult.davies_bouldin_index.toFixed(4)
                : 'N/A'}
            </p>
            <span className="text-[11px] text-slate-500">Lower = better separation</span>
          </div>

          <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
            <span className="text-xs text-slate-400 font-semibold uppercase">Stability (ARI)</span>
            <p className="text-xl font-bold text-purple-400 mt-1">
              {clusteringResult.stability_score !== null && clusteringResult.stability_score !== undefined
                ? clusteringResult.stability_score.toFixed(4)
                : '1.0000 (Deterministic)'}
            </p>
            <span className="text-[11px] text-slate-500">Cross-seed agreement</span>
          </div>

          <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
            <span className="text-xs text-slate-400 font-semibold uppercase">Latency</span>
            <p className="text-xl font-bold text-slate-100 mt-1">{clusteringResult.execution_time_ms} ms</p>
            <span className="text-[11px] text-slate-500">{clusteringResult.algorithm.toUpperCase()}</span>
          </div>
        </div>
      )}

      {/* Visualization and Distribution Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <ScatterPlot2D points={vizPoints} method="svd" />

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
          <h4 className="text-sm font-semibold text-slate-200">Cluster Size Distribution</h4>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                <XAxis dataKey="name" stroke="#64748b" fontSize={11} />
                <YAxis stroke="#64748b" fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '8px', fontSize: '12px' }}
                />
                <Bar dataKey="size" fill="#3b82f6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Discovered Cluster Summaries Cards */}
      {clusteringResult && (
        <div className="space-y-4">
          <h3 className="text-base font-bold text-slate-100">Discovered Cluster Profiles</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {clusteringResult.cluster_summaries.map((c) => (
              <div key={c.cluster_id} className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="w-3 h-3 rounded-full bg-blue-500" />
                    <h4 className="font-semibold text-sm text-slate-200">{c.name}</h4>
                    {c.is_true_medoid && (
                      <span className="text-[10px] bg-purple-500/20 text-purple-300 border border-purple-500/30 px-1.5 py-0.5 rounded font-bold">
                        TRUE MEDOID
                      </span>
                    )}
                  </div>
                  <span className="text-xs bg-slate-800 px-2 py-0.5 rounded text-slate-300 font-mono">
                    {c.size} logs ({c.percentage}%)
                  </span>
                </div>

                <div className="space-y-1">
                  <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
                    Representative Template / Medoid:
                  </span>
                  <p className="font-mono text-xs text-emerald-400 bg-slate-950 p-2.5 rounded-lg border border-slate-800">
                    {c.representative_template}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-1.5 pt-1">
                  <span className="text-[11px] text-slate-400 mr-1">Top Features:</span>
                  {c.top_terms.map((t) => (
                    <span key={t} className="px-2 py-0.5 rounded bg-blue-950/60 text-blue-300 border border-blue-800/40 text-[10px] font-mono">
                      {t}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* DIAGNOSTIC MODAL */}
      {showDiagnosticModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 backdrop-blur-sm p-4">
          <div className="bg-slate-900 border border-slate-800 rounded-xl max-w-2xl w-full p-6 space-y-4 shadow-2xl relative">
            <button
              onClick={() => setShowDiagnosticModal(null)}
              className="absolute right-4 top-4 text-slate-400 hover:text-slate-200"
            >
              <X className="w-5 h-5" />
            </button>

            {/* Elbow Curve Modal */}
            {showDiagnosticModal === 'elbow' && elbowData && (
              <div className="space-y-4">
                <div className="flex items-center gap-2">
                  <Compass className="w-5 h-5 text-blue-400" />
                  <h3 className="text-lg font-bold text-white">K-Means Elbow & Silhouette Curve</h3>
                </div>
                <p className="text-xs text-slate-400">
                  Empirical inertia and silhouette score across k=2..8. Suggested optimal k: <strong className="text-blue-400">{elbowData.optimal_k}</strong>.
                </p>
                <div className="h-64 bg-slate-950 p-3 rounded-lg border border-slate-800">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={elbowData.points}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="k" stroke="#64748b" label={{ value: 'Clusters (k)', position: 'insideBottom', offset: -5 }} />
                      <YAxis stroke="#64748b" />
                      <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155' }} />
                      <Line type="monotone" dataKey="inertia" stroke="#3b82f6" strokeWidth={2} name="Inertia (SSE)" />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}

            {/* K-Distance Plot Modal */}
            {showDiagnosticModal === 'kdist' && kDistData && (
              <div className="space-y-4">
                <div className="flex items-center gap-2">
                  <Sliders className="w-5 h-5 text-indigo-400" />
                  <h3 className="text-lg font-bold text-white">DBSCAN k-Distance Graph (k={kDistData.k})</h3>
                </div>
                <p className="text-xs text-slate-400">
                  Sorted cosine distance to k-th nearest neighbor. Knee point suggests &epsilon; &asymp; <strong className="text-indigo-400">{kDistData.suggested_eps}</strong>.
                </p>
                <div className="h-64 bg-slate-950 p-3 rounded-lg border border-slate-800">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={kDistData.distances.map((d, i) => ({ index: i, distance: d }))}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="index" stroke="#64748b" />
                      <YAxis stroke="#64748b" />
                      <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155' }} />
                      <Line type="monotone" dataKey="distance" stroke="#8b5cf6" dot={false} strokeWidth={2} name="Distance" />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}

            {/* Dendrogram Tree Modal */}
            {showDiagnosticModal === 'dendrogram' && clusteringResult?.dendrogram && (
              <div className="space-y-4">
                <div className="flex items-center gap-2">
                  <GitMerge className="w-5 h-5 text-purple-400" />
                  <h3 className="text-lg font-bold text-white">Agglomerative Dendrogram Hierarchy</h3>
                </div>
                <p className="text-xs text-slate-400">
                  Computed via SciPy hierarchical linkage ({clusteringResult.dendrogram.linkage}, {clusteringResult.dendrogram.metric}).
                </p>
                <div className="bg-slate-950 p-4 rounded-lg border border-slate-800 max-h-60 overflow-y-auto font-mono text-xs text-slate-300 divide-y divide-slate-800">
                  {clusteringResult.dendrogram.nodes.map((n: any, i: number) => (
                    <div key={i} className="py-1.5 flex items-center justify-between">
                      <span>Node {n.node_id}: Merged [{n.cluster_1}, {n.cluster_2}]</span>
                      <span className="text-purple-400">dist = {n.distance} (n={n.sample_count})</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
