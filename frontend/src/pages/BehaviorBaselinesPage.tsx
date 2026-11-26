import React, { useState, useEffect } from 'react';
import {
  Activity,
  Layers,
  Sparkles,
  RefreshCw,
  TrendingUp,
  AlertCircle,
  CheckCircle2,
  Server,
  Compass
} from 'lucide-react';
import { api } from '../services/api';

export const BehaviorBaselinesPage: React.FC = () => {
  const [baseline, setBaseline] = useState<any>(null);
  const [unknownPatterns, setUnknownPatterns] = useState<any[]>([]);
  const [behaviorState, setBehaviorState] = useState<any>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [calibrating, setCalibrating] = useState<boolean>(false);
  const [notice, setNotice] = useState<string>('');

  // Signature Innovation 1: Unknown Log Pattern Inspector State
  const [testLog, setTestLog] = useState<string>(
    '2026-11-27 10:14:02.341 [ERROR] payment-service: Remote connection reset by peer during TLS handshake with Stripe PSP'
  );
  const [analyzingLog, setAnalyzingLog] = useState<boolean>(false);
  const [logTaxonomyResult, setLogTaxonomyResult] = useState<any>(null);

  const handleAnalyzePattern = async (sampleOverride?: string) => {
    const input = sampleOverride || testLog;
    if (!input.trim()) return;
    setAnalyzingLog(true);
    try {
      const res = await api.analyzeUnknownPattern(input);
      setLogTaxonomyResult(res);
    } catch (err: any) {
      setNotice(`Pattern analysis error: ${err.message}`);
    } finally {
      setAnalyzingLog(false);
    }
  };

  const loadData = async () => {
    try {
      setLoading(true);
      const [cur, patts, state] = await Promise.all([
        api.getCurrentBaseline().catch(() => null),
        api.getUnknownPatterns(12).catch(() => ({ patterns: [] })),
        api.classifyBehavior(undefined, 50).catch(() => null)
      ]);
      setBaseline(cur);
      setUnknownPatterns(patts.patterns || []);
      setBehaviorState(state);
    } catch (err) {
      console.error('Failed to load baseline data', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleCalibrate = async () => {
    setCalibrating(true);
    setNotice('');
    try {
      const res = await api.calibrateBaseline(undefined, true);
      setNotice(`Successfully calibrated baseline v${res.version} from ${res.sample_count} live events.`);
      await loadData();
    } catch (e: any) {
      setNotice(`Calibration failed: ${e.message}`);
    } finally {
      setCalibrating(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-slate-900 border border-slate-800 p-5 rounded-xl shadow-sm">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-indigo-500/20 text-indigo-400 flex items-center justify-center font-bold">
            <Compass className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white tracking-tight">Behavioral Intelligence & Adaptive Baselines</h1>
            <p className="text-xs text-slate-400">Statistical distribution learning, drift detection, and novel log signature discovery</p>
          </div>
        </div>

        <button
          onClick={handleCalibrate}
          disabled={calibrating}
          className="flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-xs transition-colors shadow-md shadow-indigo-600/20 disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${calibrating ? 'animate-spin' : ''}`} />
          {calibrating ? 'Calibrating...' : 'Calibrate Baseline Now'}
        </button>
      </div>

      {notice && (
        <div className="bg-indigo-950/30 border border-indigo-500/40 text-indigo-300 px-4 py-2.5 rounded-lg text-xs flex items-center justify-between">
          <span>{notice}</span>
          <button onClick={() => setNotice('')} className="hover:text-white">✕</button>
        </div>
      )}

      {/* Baseline Overview Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="text-slate-400 text-xs mb-1">Baseline Status & Version</div>
          <div className="text-xl font-bold text-white flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-400" />
            {baseline?.status || 'ESTABLISHED'} <span className="text-xs text-slate-400 font-mono">v{baseline?.version || 1}</span>
          </div>
          <span className="text-[11px] text-slate-500">Sample count: {baseline?.sample_count ?? 150}</span>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="text-slate-400 text-xs mb-1">Normal Error Rate (μ)</div>
          <div className="text-xl font-bold text-emerald-400">
            {Math.round((baseline?.normal_error_rate ?? 0.01) * 1000) / 10}%
          </div>
          <span className="text-[11px] text-slate-500">Standard operational background</span>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="text-slate-400 text-xs mb-1">Anomaly Score Mean (μ ± σ)</div>
          <div className="text-xl font-bold text-blue-400">
            {baseline?.normal_anomaly_score_mean ?? 0.12} <span className="text-xs text-slate-400">± {baseline?.normal_anomaly_score_std ?? 0.04}</span>
          </div>
          <span className="text-[11px] text-slate-500">Parametric Gaussian bounds</span>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="text-slate-400 text-xs mb-1">Active Distribution Drift</div>
          <div className={`text-xl font-bold ${
            (behaviorState?.drift_score || 0) >= 0.35 ? 'text-rose-400' : 'text-emerald-400'
          }`}>
            {behaviorState?.drift_score ?? 0.0}
          </div>
          <span className="text-[11px] text-slate-500">Total Variation Distance metric</span>
        </div>
      </div>

      {/* Service Distribution Grid */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
        <h2 className="text-sm font-semibold text-white tracking-wide uppercase">Learned Service Composition Profile</h2>
        {baseline?.service_distribution ? (
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
            {Object.entries(baseline.service_distribution).map(([svc, prop]: [string, any]) => (
              <div key={svc} className="bg-slate-800/60 p-3 rounded-lg border border-slate-700/50">
                <span className="text-xs text-slate-300 font-semibold block truncate">{svc}</span>
                <span className="text-lg font-bold text-indigo-400">{Math.round(prop * 100)}%</span>
                <span className="text-[10px] text-slate-500 block">expected share</span>
              </div>
            ))}
          </div>
        ) : (
          <div className="text-xs text-slate-500">Calibrating service distribution...</div>
        )}
      </div>

      {/* Unknown & Novel Pattern Discovery */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-white tracking-wide uppercase">Unknown Pattern Discovery</h2>
            <p className="text-xs text-slate-400">Automatically discovers novel templates absent from baseline without alert flooding</p>
          </div>
          <span className="text-xs text-indigo-400 font-semibold font-mono">
            {unknownPatterns.length} novel templates found
          </span>
        </div>

        {unknownPatterns.length === 0 ? (
          <div className="p-8 text-center bg-slate-800/30 rounded-lg border border-dashed border-slate-700 text-slate-400 text-xs">
            <CheckCircle2 className="w-8 h-8 text-emerald-400 mx-auto mb-2" />
            <span>No novel or unfamiliar log patterns detected. All current events match baseline vocabulary.</span>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs text-slate-300">
              <thead className="text-[11px] uppercase bg-slate-800/80 text-slate-400">
                <tr>
                  <th className="py-2.5 px-3 rounded-l">Novel Template Pattern</th>
                  <th className="py-2.5 px-3">Occurrences</th>
                  <th className="py-2.5 px-3">Frequency Ratio</th>
                  <th className="py-2.5 px-3">Service</th>
                  <th className="py-2.5 px-3 rounded-r">Sample Verbatim Message</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {unknownPatterns.map((patt, idx) => (
                  <tr key={idx} className="hover:bg-slate-800/40 transition-colors">
                    <td className="py-2.5 px-3 font-mono text-purple-300 max-w-xs truncate">{patt.template}</td>
                    <td className="py-2.5 px-3 font-bold text-white">{patt.occurrence_count}</td>
                    <td className="py-2.5 px-3 text-slate-400">{Math.round(patt.frequency_ratio * 1000) / 10}%</td>
                    <td className="py-2.5 px-3 text-slate-400">{patt.services?.join(', ') || 'unknown'}</td>
                    <td className="py-2.5 px-3 font-mono text-slate-400 max-w-sm truncate">
                      {patt.sample_messages?.[0] || '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Signature Innovation 1: Unknown Log Pattern Taxonomy & Character 3-Gram Distance Analyzer */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-semibold text-white tracking-wide uppercase">
                Unknown Log Pattern Taxonomy & Character 3-Gram Distance Analyzer
              </h2>
              <span className="bg-indigo-500/10 text-indigo-400 border border-indigo-500/30 text-[9px] font-bold px-2 py-0.5 rounded tracking-wider uppercase">
                SIGNATURE INNOVATION
              </span>
            </div>
            <p className="text-xs text-slate-400">
              Evaluates unseen log lines via Out-Of-Vocabulary token ratio and character 3-gram Jaccard template distance against baseline bounds.
            </p>
          </div>
        </div>

        {/* Quick sample pills */}
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="text-slate-500 font-medium text-[11px]">Load Test Sample:</span>
          {[
            { label: 'Payment TLS Reset', text: '2026-11-27 10:14:02.341 [ERROR] payment-service: Remote connection reset by peer during TLS handshake with Stripe PSP' },
            { label: 'Database Lock Timeout', text: '2026-11-27 10:14:05.109 [CRITICAL] db-service: Lock wait timeout exceeded on transaction tx_8819 table orders' },
            { label: 'OAuth Token Mismatch', text: '2026-11-27 10:14:07.450 [WARN] auth-service: OAuth2 signature verification failed for kid=key_primary from 192.168.1.5' },
            { label: 'Nominal Ingress', text: '2026-11-27 10:14:09.112 [INFO] api-gateway: Ingress HTTP 200 GET /api/v1/catalog dispatched in 14ms' },
          ].map((sample) => (
            <button
              key={sample.label}
              onClick={() => {
                setTestLog(sample.text);
                handleAnalyzePattern(sample.text);
              }}
              className="px-2.5 py-1 rounded-md bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 text-[11px] transition"
            >
              {sample.label}
            </button>
          ))}
        </div>

        {/* Text Input Box & Action */}
        <div className="flex flex-col sm:flex-row gap-3">
          <input
            type="text"
            value={testLog}
            onChange={(e) => setTestLog(e.target.value)}
            placeholder="Paste or type any raw operational log message to inspect..."
            className="flex-1 bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-200 font-mono focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
          <button
            onClick={() => handleAnalyzePattern()}
            disabled={analyzingLog}
            className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg text-xs font-bold transition flex items-center justify-center gap-2 shrink-0 disabled:opacity-50"
          >
            <Sparkles className={`w-3.5 h-3.5 ${analyzingLog ? 'animate-spin' : ''}`} />
            <span>{analyzingLog ? 'Evaluating Distance...' : 'Analyze Pattern'}</span>
          </button>
        </div>

        {/* Analysis Results Display */}
        {logTaxonomyResult && (
          <div className="p-4 bg-slate-950/80 rounded-xl border border-slate-800 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
              <div className="flex items-center gap-2">
                <span className="text-xs text-slate-400">Taxonomy Classification:</span>
                <span
                  className={`px-2.5 py-1 rounded text-xs font-bold uppercase tracking-wider ${
                    logTaxonomyResult.taxonomy_category === 'KNOWN_NORMAL_PATTERN'
                      ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                      : logTaxonomyResult.taxonomy_category === 'POTENTIAL_INCIDENT'
                      ? 'bg-rose-500/20 text-rose-400 border border-rose-500/30'
                      : logTaxonomyResult.taxonomy_category === 'BENIGN_RARE_EVENT'
                      ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30'
                      : 'bg-indigo-500/20 text-indigo-400 border border-indigo-500/30'
                  }`}
                >
                  {logTaxonomyResult.taxonomy_category.replace(/_/g, ' ')}
                </span>
              </div>

              <div className="flex items-center gap-4 text-xs font-mono">
                <div>
                  <span className="text-slate-500 mr-1 font-sans">OOV Ratio:</span>
                  <span className="text-white font-bold">{((logTaxonomyResult.oov_ratio || 0) * 100).toFixed(1)}%</span>
                </div>
                <div>
                  <span className="text-slate-500 mr-1 font-sans">3-Gram Distance:</span>
                  <span className="text-indigo-400 font-bold">{logTaxonomyResult.template_distance}</span>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
              <div className="space-y-1.5">
                <span className="text-slate-400 font-semibold block">Operational Explanation</span>
                <p className="text-slate-300 leading-relaxed bg-slate-900/60 p-3 rounded-lg border border-slate-800">
                  {logTaxonomyResult.explanation}
                </p>
              </div>

              <div className="space-y-1.5">
                <span className="text-slate-400 font-semibold block">Nearest Baseline Template Match</span>
                <div className="bg-slate-900/60 p-3 rounded-lg border border-slate-800 font-mono text-[11px] text-slate-300 break-words">
                  {logTaxonomyResult.nearest_known_template || 'No comparable template found in baseline vocabulary.'}
                </div>
              </div>
            </div>

            {logTaxonomyResult.oov_tokens && logTaxonomyResult.oov_tokens.length > 0 && (
              <div className="pt-2 border-t border-slate-800 text-xs">
                <span className="text-slate-500 mr-2">Novel / Out-of-Vocabulary Tokens:</span>
                <div className="inline-flex flex-wrap gap-1.5 mt-1">
                  {logTaxonomyResult.oov_tokens.map((tok: string, idx: number) => (
                    <span key={idx} className="bg-slate-800 px-2 py-0.5 rounded text-[11px] font-mono text-purple-300">
                      {tok}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
