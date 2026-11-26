import React, { useState, useEffect } from 'react';
import {
  Sparkles,
  GitCommit,
  Layers,
  ArrowRight,
  Calculator,
  Code,
  Network,
  AlertTriangle,
  ScatterChart,
  CheckCircle2,
  Play
} from 'lucide-react';
import { api } from '../services/api';

export const MLExecutionLabPage: React.FC = () => {
  const [activeStage, setActiveStage] = useState<number>(1);
  const [pipelineData, setPipelineData] = useState<any>(null);
  const [loading, setLoading] = useState<boolean>(true);

  // Pairwise calculator state
  const [msgA, setMsgA] = useState<string>(
    '2026-11-26 12:00:01.120 [INFO] auth-service: User user_101 authenticated successfully via OAuth2 Bearer token from IP 192.168.1.45'
  );
  const [msgB, setMsgB] = useState<string>(
    '2026-11-26 12:00:05.100 [WARN] auth-service: Failed authentication for user user_999 from 185.220.101.5: password mismatch'
  );
  const [simData, setSimData] = useState<any>(null);
  const [simLoading, setSimLoading] = useState<boolean>(false);

  // Association Rule Mining State
  const [assocData, setAssocData] = useState<any>(null);
  const [assocLoading, setAssocLoading] = useState<boolean>(false);
  const [minSupport, setMinSupport] = useState<number>(0.08);
  const [minConfidence, setMinConfidence] = useState<number>(0.40);
  const [windowSize, setWindowSize] = useState<number>(5);

  const runAssociationRules = async () => {
    try {
      setAssocLoading(true);
      const res = await api.mineAssociationRules(undefined, undefined, windowSize, minSupport, minConfidence);
      setAssocData(res);
    } catch (err) {
      console.error('Failed to mine association rules', err);
    } finally {
      setAssocLoading(false);
    }
  };

  const loadPipeline = async () => {
    try {
      setLoading(true);
      const data = await api.inspectMLPipeline();
      setPipelineData(data);
    } catch (err) {
      console.error('Failed to run ML pipeline inspection', err);
    } finally {
      setLoading(false);
    }
  };

  const runSimilarity = async () => {
    try {
      setSimLoading(true);
      const res = await api.calculateSimilarity(msgA, msgB);
      setSimData(res);
    } catch (err) {
      console.error('Failed to calculate similarity', err);
    } finally {
      setSimLoading(false);
    }
  };

  useEffect(() => {
    loadPipeline();
    runSimilarity();
    runAssociationRules();
  }, []);

  const stages = [
    { num: 1, title: 'Raw Input', desc: 'Raw strings & byte encoding' },
    { num: 2, title: 'Preprocessing', desc: 'Masking & regex sanitization' },
    { num: 3, title: 'Features', desc: 'TF-IDF matrix & IDF weights' },
    { num: 4, title: 'Similarity', desc: 'Cosine, Euclidean, Jaccard' },
    { num: 5, title: 'Clustering', desc: 'K-Means & DBSCAN partitions' },
    { num: 6, title: 'Anomaly', desc: 'Isolation Forest scoring' },
    { num: 7, title: 'Reduction', desc: '2D TruncatedSVD projection' },
    { num: 8, title: 'Interpretation', desc: 'Synthesized cluster semantics' },
    { num: 9, title: 'Association Rules', desc: 'Support, Confidence, Lift' },
  ];

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-slate-900 border border-slate-800 p-5 rounded-xl shadow-sm">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-blue-600/20 text-blue-400 flex items-center justify-center font-bold">
            <Calculator className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white tracking-tight">ML Execution Lab & Mathematical Inspector</h1>
            <p className="text-xs text-slate-400">Step-by-step pedagogical walkthrough of every mathematical state in the pipeline</p>
          </div>
        </div>

        <button
          onClick={loadPipeline}
          className="flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-xs font-semibold"
        >
          <Play className="w-3.5 h-3.5" /> Re-execute Pipeline
        </button>
      </div>

      {/* 8-Stage Interactive Stepper */}
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2">
        {stages.map((st) => {
          const isActive = activeStage === st.num;
          return (
            <button
              key={st.num}
              onClick={() => setActiveStage(st.num)}
              className={`p-3 rounded-xl border text-left transition-all ${
                isActive
                  ? 'bg-blue-600 text-white border-blue-500 shadow-md shadow-blue-600/30'
                  : 'bg-slate-900 text-slate-300 border-slate-800 hover:bg-slate-850 hover:border-slate-700'
              }`}
            >
              <div className="text-[10px] font-bold uppercase tracking-wider opacity-75">
                Stage {st.num}
              </div>
              <div className="text-xs font-bold truncate mt-0.5">{st.title}</div>
              <div className={`text-[10px] truncate mt-1 ${isActive ? 'text-blue-100' : 'text-slate-500'}`}>
                {st.desc}
              </div>
            </button>
          );
        })}
      </div>

      {/* Active Stage Display Panel */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-sm min-h-[350px]">
        {loading ? (
          <div className="p-12 text-center text-slate-500 text-xs">Computing ML pipeline intermediate states...</div>
        ) : !pipelineData ? (
          <div className="p-12 text-center text-slate-500 text-xs">Pipeline data unavailable.</div>
        ) : (
          <div className="space-y-4">
            {/* Stage 1: Raw Input */}
            {activeStage === 1 && (
              <div className="space-y-3">
                <h3 className="text-sm font-bold text-white uppercase tracking-wide">
                  Stage 1: Raw Stream Ingestion ({pipelineData.stage_1_raw_input.length} events)
                </h3>
                <p className="text-xs text-slate-400">
                  Unprocessed utf-8 character sequences as received from transport sockets.
                </p>
                <div className="bg-slate-950 border border-slate-800 rounded-lg p-3 space-y-2 font-mono text-xs max-h-96 overflow-y-auto">
                  {pipelineData.stage_1_raw_input.map((item: any) => (
                    <div key={item.line_number} className="text-slate-300 hover:text-white truncate">
                      <span className="text-slate-600 mr-2 select-none">[{item.line_number}]</span>
                      <span>{item.raw_text}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Stage 2: Preprocessing */}
            {activeStage === 2 && (
              <div className="space-y-3">
                <h3 className="text-sm font-bold text-white uppercase tracking-wide">
                  Stage 2: Entity Masking & Sanitization
                </h3>
                <p className="text-xs text-slate-400">
                  Normalizes volatile tokens (IPs, UUIDs, timestamps, numbers) into invariant tokens for stable clustering.
                </p>
                <div className="space-y-2 max-h-96 overflow-y-auto">
                  {pipelineData.stage_2_preprocessing.map((item: any) => (
                    <div key={item.line_number} className="bg-slate-950 border border-slate-800 p-3 rounded-lg text-xs space-y-1">
                      <div className="text-slate-500 line-through truncate font-mono text-[11px]">
                        {item.original}
                      </div>
                      <div className="text-emerald-400 font-mono text-xs truncate">
                        → {item.sanitized}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Stage 3: Feature Engineering */}
            {activeStage === 3 && (
              <div className="space-y-4">
                <h3 className="text-sm font-bold text-white uppercase tracking-wide">
                  Stage 3: TF-IDF Vector Space & Sparsity
                </h3>
                <div className="grid grid-cols-3 gap-4 text-xs">
                  <div className="bg-slate-800/60 p-3 rounded-lg border border-slate-700/50">
                    <span className="text-slate-400 block text-[10px]">Vocabulary Size</span>
                    <span className="text-xl font-bold text-white">{pipelineData.stage_3_feature_engineering.vocabulary_size} terms</span>
                  </div>
                  <div className="bg-slate-800/60 p-3 rounded-lg border border-slate-700/50">
                    <span className="text-slate-400 block text-[10px]">Matrix Dimensions</span>
                    <span className="text-xl font-bold text-blue-400 font-mono">
                      {pipelineData.stage_3_feature_engineering.matrix_shape.join(' × ')}
                    </span>
                  </div>
                  <div className="bg-slate-800/60 p-3 rounded-lg border border-slate-700/50">
                    <span className="text-slate-400 block text-[10px]">CSR Matrix Sparsity</span>
                    <span className="text-xl font-bold text-purple-400 font-mono">
                      {pipelineData.stage_3_feature_engineering.matrix_sparsity_pct}%
                    </span>
                  </div>
                </div>

                <div className="space-y-2">
                  <span className="text-xs font-semibold text-slate-300">Top Inverse Document Frequency (IDF) Terms:</span>
                  <div className="flex flex-wrap gap-2">
                    {pipelineData.stage_3_feature_engineering.top_idf_terms.map((t: any, idx: number) => (
                      <span key={idx} className="bg-slate-800 px-2.5 py-1 rounded border border-slate-700 text-xs font-mono text-slate-300">
                        {t.term} <strong className="text-blue-400">({t.idf_weight})</strong>
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {/* Stage 4: Similarity Calculation */}
            {activeStage === 4 && (
              <div className="space-y-4">
                <h3 className="text-sm font-bold text-white uppercase tracking-wide">
                  Stage 4: Mathematical Metric Comparison
                </h3>
                <div className="grid grid-cols-3 gap-4">
                  <div className="bg-slate-800/60 p-4 rounded-lg border border-slate-700/50 text-center">
                    <span className="text-[10px] text-slate-400 block uppercase font-semibold">Cosine Similarity</span>
                    <span className="text-2xl font-bold text-emerald-400 font-mono">
                      {pipelineData.stage_4_similarity_calculation.cosine_similarity}
                    </span>
                    <span className="text-[10px] text-slate-500 block mt-1">cos(θ) ∈ [0, 1]</span>
                  </div>

                  <div className="bg-slate-800/60 p-4 rounded-lg border border-slate-700/50 text-center">
                    <span className="text-[10px] text-slate-400 block uppercase font-semibold">Euclidean Distance</span>
                    <span className="text-2xl font-bold text-blue-400 font-mono">
                      {pipelineData.stage_4_similarity_calculation.euclidean_distance}
                    </span>
                    <span className="text-[10px] text-slate-500 block mt-1">||A - B||₂</span>
                  </div>

                  <div className="bg-slate-800/60 p-4 rounded-lg border border-slate-700/50 text-center">
                    <span className="text-[10px] text-slate-400 block uppercase font-semibold">Jaccard Token Index</span>
                    <span className="text-2xl font-bold text-purple-400 font-mono">
                      {pipelineData.stage_4_similarity_calculation.jaccard_similarity}
                    </span>
                    <span className="text-[10px] text-slate-500 block mt-1">|A ∩ B| / |A ∪ B|</span>
                  </div>
                </div>

                <div className="p-3 bg-slate-950 border border-slate-800 rounded-lg text-xs space-y-1 font-mono">
                  <span className="text-slate-400 block font-sans text-[11px] font-semibold">Compared Message Vectors:</span>
                  <div className="text-emerald-400 truncate">A: {pipelineData.stage_4_similarity_calculation.compared_messages.message_1}</div>
                  <div className="text-blue-400 truncate">B: {pipelineData.stage_4_similarity_calculation.compared_messages.message_2}</div>
                </div>
              </div>
            )}

            {/* Stage 5: Clustering Pipeline */}
            {activeStage === 5 && (
              <div className="space-y-4">
                <h3 className="text-sm font-bold text-white uppercase tracking-wide">
                  Stage 5: Unsupervised Clustering Pipeline (K-Means)
                </h3>
                <div className="grid grid-cols-4 gap-4 text-xs">
                  <div className="bg-slate-800/60 p-3 rounded-lg border border-slate-700/50">
                    <span className="text-slate-400 block text-[10px]">Optimal Clusters (k)</span>
                    <span className="text-xl font-bold text-white">{pipelineData.stage_5_clustering_pipeline.k_clusters}</span>
                  </div>
                  <div className="bg-slate-800/60 p-3 rounded-lg border border-slate-700/50">
                    <span className="text-slate-400 block text-[10px]">Silhouette Score</span>
                    <span className="text-xl font-bold text-emerald-400">
                      {pipelineData.stage_5_clustering_pipeline.silhouette_score ?? 'N/A'}
                    </span>
                  </div>
                  <div className="bg-slate-800/60 p-3 rounded-lg border border-slate-700/50">
                    <span className="text-slate-400 block text-[10px]">Davies-Bouldin Index</span>
                    <span className="text-xl font-bold text-blue-400">
                      {pipelineData.stage_5_clustering_pipeline.davies_bouldin_index ?? 'N/A'}
                    </span>
                  </div>
                  <div className="bg-slate-800/60 p-3 rounded-lg border border-slate-700/50">
                    <span className="text-slate-400 block text-[10px]">Geometric Inertia</span>
                    <span className="text-xl font-bold text-purple-400">
                      {pipelineData.stage_5_clustering_pipeline.inertia}
                    </span>
                  </div>
                </div>
              </div>
            )}

            {/* Stage 6: Anomaly Detection */}
            {activeStage === 6 && (
              <div className="space-y-4">
                <h3 className="text-sm font-bold text-white uppercase tracking-wide">
                  Stage 6: Isolation Forest Anomaly Detection
                </h3>
                <div className="grid grid-cols-3 gap-4 text-xs">
                  <div className="bg-slate-800/60 p-3 rounded-lg border border-slate-700/50">
                    <span className="text-slate-400 block text-[10px]">Anomalies Isolated</span>
                    <span className="text-xl font-bold text-rose-400">
                      {pipelineData.stage_6_anomaly_detection.anomalies_detected}
                    </span>
                  </div>
                  <div className="bg-slate-800/60 p-3 rounded-lg border border-slate-700/50">
                    <span className="text-slate-400 block text-[10px]">Contamination Ratio</span>
                    <span className="text-xl font-bold text-white">
                      {pipelineData.stage_6_anomaly_detection.contamination * 100}%
                    </span>
                  </div>
                  <div className="bg-slate-800/60 p-3 rounded-lg border border-slate-700/50">
                    <span className="text-slate-400 block text-[10px]">Anomalous Line Numbers</span>
                    <span className="text-sm font-bold text-amber-400 font-mono">
                      {pipelineData.stage_6_anomaly_detection.anomalous_line_numbers.join(', ') || 'None'}
                    </span>
                  </div>
                </div>
              </div>
            )}

            {/* Stage 7: Reduction */}
            {activeStage === 7 && (
              <div className="space-y-4">
                <h3 className="text-sm font-bold text-white uppercase tracking-wide">
                  Stage 7: TruncatedSVD 2D Latent Projection
                </h3>
                <div className="flex items-center justify-between text-xs">
                  <span className="text-slate-400">Total Variance Preserved in 2D Plane:</span>
                  <span className="text-emerald-400 font-bold font-mono">
                    {pipelineData.stage_7_dimensionality_reduction.explained_variance_pct}%
                  </span>
                </div>
                <div className="bg-slate-950 border border-slate-800 rounded-lg p-3 font-mono text-xs max-h-64 overflow-y-auto space-y-1">
                  {pipelineData.stage_7_dimensionality_reduction.projected_points.map((pt: any) => (
                    <div key={pt.line_number} className="flex items-center justify-between text-slate-300">
                      <span>Line {pt.line_number} → (x: {pt.x}, y: {pt.y})</span>
                      <span className={pt.is_anomaly ? 'text-rose-400 font-bold' : 'text-slate-500'}>
                        Cluster {pt.cluster} {pt.is_anomaly ? '[ANOMALY]' : ''}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Stage 8: Interpretation */}
            {activeStage === 8 && (
              <div className="space-y-4">
                <h3 className="text-sm font-bold text-white uppercase tracking-wide">
                  Stage 8: Synthesized Narrative Interpretation
                </h3>
                <div className="p-4 bg-slate-800/60 border border-slate-700/50 rounded-lg text-xs space-y-2">
                  <p className="text-slate-200">{pipelineData.stage_8_final_interpretation.cluster_summary}</p>
                  <p className="text-slate-300">{pipelineData.stage_8_final_interpretation.anomaly_verdict}</p>
                </div>
              </div>
            )}

            {/* Stage 9: Association Rule Mining (Phase 13 / Gate G22) */}
            {activeStage === 9 && (
              <div className="space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <h3 className="text-sm font-bold text-white uppercase tracking-wide">
                      Stage 9: Association Rule Mining (Support, Confidence, Lift)
                    </h3>
                    <p className="text-xs text-slate-400">
                      Discovers correlated sequence patterns, microservice fault cascades, and failure precursors.
                    </p>
                  </div>
                  <button
                    onClick={runAssociationRules}
                    disabled={assocLoading}
                    className="px-3 py-1.5 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-xs font-semibold transition disabled:opacity-50"
                  >
                    {assocLoading ? 'Mining...' : 'Re-mine Rules'}
                  </button>
                </div>

                {/* Hyperparameter Controls */}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 p-3 bg-slate-950 rounded-lg border border-slate-800 text-xs">
                  <div>
                    <span className="text-slate-400 block mb-1">Window Size: {windowSize} logs</span>
                    <input
                      type="range"
                      min={2}
                      max={15}
                      value={windowSize}
                      onChange={(e) => setWindowSize(Number(e.target.value))}
                      className="w-full accent-blue-500"
                    />
                  </div>
                  <div>
                    <span className="text-slate-400 block mb-1">Min Support: {Math.round(minSupport * 100)}%</span>
                    <input
                      type="range"
                      min={0.02}
                      max={0.50}
                      step={0.01}
                      value={minSupport}
                      onChange={(e) => setMinSupport(Number(e.target.value))}
                      className="w-full accent-blue-500"
                    />
                  </div>
                  <div>
                    <span className="text-slate-400 block mb-1">Min Confidence: {Math.round(minConfidence * 100)}%</span>
                    <input
                      type="range"
                      min={0.10}
                      max={0.90}
                      step={0.05}
                      value={minConfidence}
                      onChange={(e) => setMinConfidence(Number(e.target.value))}
                      className="w-full accent-blue-500"
                    />
                  </div>
                </div>

                {/* Rules Table */}
                {assocData && assocData.rules && assocData.rules.length > 0 ? (
                  <div className="overflow-x-auto max-h-80 border border-slate-800 rounded-lg">
                    <table className="w-full text-left text-xs text-slate-300">
                      <thead className="text-[11px] uppercase bg-slate-800/80 text-slate-400 sticky top-0">
                        <tr>
                          <th className="py-2 px-3">Antecedent (A)</th>
                          <th className="py-2 px-3">Consequent (B)</th>
                          <th className="py-2 px-3">Support</th>
                          <th className="py-2 px-3">Confidence</th>
                          <th className="py-2 px-3">Lift</th>
                          <th className="py-2 px-3">SRE Interpretation</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-800 font-mono">
                        {assocData.rules.map((rule: any, idx: number) => (
                          <tr key={idx} className="hover:bg-slate-800/40">
                            <td className="py-2 px-3 text-purple-300">{rule.antecedent.join(', ')}</td>
                            <td className="py-2 px-3 text-emerald-300">{rule.consequent.join(', ')}</td>
                            <td className="py-2 px-3 text-slate-400">{Math.round(rule.support * 100)}%</td>
                            <td className="py-2 px-3 text-white font-bold">{Math.round(rule.confidence * 100)}%</td>
                            <td className="py-2 px-3 text-amber-400 font-bold">{rule.lift}x</td>
                            <td className="py-2 px-3 text-slate-300 font-sans text-[11px]">{rule.interpretation}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <div className="p-8 text-center text-slate-500 text-xs bg-slate-950/60 rounded-lg border border-slate-800">
                    No association rules met the specified support & confidence thresholds. Adjust thresholds above.
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Interactive Pairwise Comparison Tool */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-sm space-y-4">
        <h2 className="text-sm font-bold text-white tracking-wide uppercase">
          Interactive Pairwise Vector Calculator
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="text-[11px] font-semibold text-slate-400 block mb-1">Message A:</label>
            <textarea
              rows={2}
              value={msgA}
              onChange={(e) => setMsgA(e.target.value)}
              className="w-full bg-slate-800 text-slate-200 border border-slate-700 rounded-lg p-2.5 text-xs font-mono outline-none"
            />
          </div>

          <div>
            <label className="text-[11px] font-semibold text-slate-400 block mb-1">Message B:</label>
            <textarea
              rows={2}
              value={msgB}
              onChange={(e) => setMsgB(e.target.value)}
              className="w-full bg-slate-800 text-slate-200 border border-slate-700 rounded-lg p-2.5 text-xs font-mono outline-none"
            />
          </div>
        </div>

        <button
          onClick={runSimilarity}
          disabled={simLoading}
          className="flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold shadow-md shadow-blue-600/20"
        >
          {simLoading ? 'Calculating...' : 'Compute Pairwise Math'}
        </button>

        {simData && (
          <div className="pt-4 border-t border-slate-800 space-y-3">
            <div className="grid grid-cols-3 gap-3 text-center">
              <div className="bg-slate-800/60 p-3 rounded-lg border border-slate-700/50">
                <span className="text-[10px] text-slate-400 block">Cosine Similarity</span>
                <span className="text-xl font-bold text-emerald-400 font-mono">
                  {simData.metrics.cosine_similarity}
                </span>
              </div>
              <div className="bg-slate-800/60 p-3 rounded-lg border border-slate-700/50">
                <span className="text-[10px] text-slate-400 block">Euclidean Distance</span>
                <span className="text-xl font-bold text-blue-400 font-mono">
                  {simData.metrics.euclidean_distance}
                </span>
              </div>
              <div className="bg-slate-800/60 p-3 rounded-lg border border-slate-700/50">
                <span className="text-[10px] text-slate-400 block">Jaccard Token Index</span>
                <span className="text-xl font-bold text-purple-400 font-mono">
                  {simData.metrics.jaccard_similarity}
                </span>
              </div>
            </div>

            <div className="p-3 bg-slate-950 border border-slate-800 rounded-lg text-xs font-mono text-slate-300">
              <span className="text-slate-400 block font-sans text-[11px] mb-1 font-semibold">Step-by-Step Arithmetic:</span>
              <p className="text-emerald-400">{simData.step_by_step_arithmetic.cosine_formula}</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
