import React, { useState, useEffect } from 'react';
import {
  AlertTriangle,
  ShieldCheck,
  CheckCircle2,
  RefreshCw,
  Terminal,
  Copy,
  Check,
  Clock,
  ArrowRight,
  ExternalLink,
  ChevronRight,
  Layers,
  Sparkles
} from 'lucide-react';
import { api } from '../services/api';

export interface IncidentIntelligenceProps {
  activeDatasetId?: string;
}

export const IncidentIntelligencePage: React.FC<IncidentIntelligenceProps> = ({ activeDatasetId }) => {
  const [incidents, setIncidents] = useState<any[]>([]);
  const [selectedIncident, setSelectedIncident] = useState<any | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [detailLoading, setDetailLoading] = useState<boolean>(false);
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [copiedCmd, setCopiedCmd] = useState<string | null>(null);
  const [recoveryNotice, setRecoveryNotice] = useState<string>('');
  const [verifying, setVerifying] = useState<boolean>(false);

  const fetchIncidents = async () => {
    try {
      setLoading(true);
      const params: any = {};
      if (statusFilter !== 'ALL') params.status = statusFilter;
      const data = await api.getIncidents(params);
      setIncidents(data);
      if (data.length > 0 && !selectedIncident) {
        loadIncidentDetail(data[0].id);
      }
    } catch (err) {
      console.error('Failed to load incidents', err);
    } finally {
      setLoading(false);
    }
  };

  const loadIncidentDetail = async (id: string) => {
    try {
      setDetailLoading(true);
      const detail = await api.getIncidentDetail(id);
      setSelectedIncident(detail);
    } catch (err) {
      console.error('Failed to load incident detail', err);
    } finally {
      setDetailLoading(false);
    }
  };

  useEffect(() => {
    fetchIncidents();
  }, [statusFilter]);

  const handleStatusChange = async (newStatus: string) => {
    if (!selectedIncident) return;
    try {
      await api.updateIncidentStatus(selectedIncident.id, newStatus, `Analyst transition to ${newStatus}`);
      await loadIncidentDetail(selectedIncident.id);
      await fetchIncidents();
    } catch (e: any) {
      alert(`Status transition failed: ${e.message}`);
    }
  };

  const handleVerifyRecovery = async () => {
    if (!selectedIncident) return;
    setVerifying(true);
    setRecoveryNotice('');
    try {
      const res = await api.verifyIncidentRecovery(selectedIncident.id, 30);
      if (res.recovery_verified) {
        setRecoveryNotice(`RECOVERY CERTIFIED: ${res.summary}`);
      } else {
        setRecoveryNotice(`STILL DEGRADED: ${res.summary}`);
      }
      await loadIncidentDetail(selectedIncident.id);
      await fetchIncidents();
    } catch (e: any) {
      setRecoveryNotice(`Verification error: ${e.message}`);
    } finally {
      setVerifying(false);
    }
  };

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedCmd(text);
    setTimeout(() => setCopiedCmd(null), 2000);
  };

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-slate-900 border border-slate-800 p-5 rounded-xl shadow-sm">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-rose-500/20 text-rose-400 flex items-center justify-center font-bold">
            <AlertTriangle className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white tracking-tight">Incident Intelligence & Triage</h1>
            <p className="text-xs text-slate-400">Automated multi-service correlation, explainable root-cause, and SRE resolution</p>
          </div>
        </div>

        {/* Status Filter */}
        <div className="flex items-center gap-2">
          <span className="text-xs text-slate-400">Filter:</span>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="bg-slate-800 text-xs text-slate-200 border border-slate-700 rounded-lg px-3 py-1.5 outline-none"
          >
            <option value="ALL">All Statuses</option>
            <option value="DETECTED">DETECTED</option>
            <option value="INVESTIGATING">INVESTIGATING</option>
            <option value="ACKNOWLEDGED">ACKNOWLEDGED</option>
            <option value="RECOVERING">RECOVERING</option>
            <option value="RESOLVED">RESOLVED</option>
          </select>
          <button
            onClick={async () => {
              setVerifying(true);
              try {
                await api.triggerCorrelation(undefined, 150);
                await fetchIncidents();
              } finally {
                setVerifying(false);
              }
            }}
            disabled={verifying}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-semibold transition"
          >
            <Sparkles className="w-3.5 h-3.5" />
            <span>Correlate Live Telemetry</span>
          </button>
          <button
            onClick={fetchIncidents}
            className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Main Split Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Column: Incidents List */}
        <div className="lg:col-span-5 space-y-3">
          <h2 className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
            Incident Candidates ({incidents.length})
          </h2>

          {loading ? (
            <div className="p-8 text-center text-slate-500 text-xs">Loading incident candidates...</div>
          ) : incidents.length === 0 ? (
            <div className="p-8 text-center bg-slate-900 border border-dashed border-slate-800 rounded-xl text-slate-400 text-xs">
              <CheckCircle2 className="w-8 h-8 text-emerald-400 mx-auto mb-2" />
              <span>No incident candidates found matching filter criteria.</span>
            </div>
          ) : (
            <div className="space-y-2.5 max-h-[750px] overflow-y-auto pr-1">
              {incidents.map((inc) => {
                const isSelected = selectedIncident?.id === inc.id;
                return (
                  <div
                    key={inc.id}
                    onClick={() => loadIncidentDetail(inc.id)}
                    className={`p-4 rounded-xl border cursor-pointer transition-all ${
                      isSelected
                        ? 'bg-slate-800/90 border-blue-500/50 shadow-md ring-1 ring-blue-500/20'
                        : 'bg-slate-900 border-slate-800 hover:bg-slate-850 hover:border-slate-700'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 mb-2">
                      <span
                        className={`text-[10px] font-bold px-2 py-0.5 rounded ${
                          inc.severity === 'CRITICAL'
                            ? 'bg-rose-500/20 text-rose-400 border border-rose-500/30'
                            : inc.severity === 'HIGH'
                            ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30'
                            : 'bg-blue-500/20 text-blue-400 border border-blue-500/30'
                        }`}
                      >
                        {inc.severity}
                      </span>

                      <span className="text-[10px] font-semibold text-slate-400 bg-slate-800 px-2 py-0.5 rounded">
                        {inc.status}
                      </span>
                    </div>

                    <h3 className="text-sm font-bold text-white mb-1 leading-snug">{inc.title}</h3>

                    <div className="flex items-center justify-between text-xs text-slate-400 pt-2 border-t border-slate-800/80">
                      <span>Service: <strong className="text-purple-300">{inc.service}</strong></span>
                      <span>Events: <strong className="text-slate-200">{inc.event_count}</strong></span>
                      {inc.recovery_verified && (
                        <span className="text-emerald-400 flex items-center gap-1 font-semibold text-[11px]">
                          <CheckCircle2 className="w-3.5 h-3.5" /> Recovered
                        </span>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Right Column: Detailed "Why This Incident?" & SRE Troubleshooting Drawer */}
        <div className="lg:col-span-7 bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-sm space-y-6">
          {detailLoading ? (
            <div className="p-12 text-center text-slate-500 text-xs">Loading incident investigation detail...</div>
          ) : !selectedIncident ? (
            <div className="p-12 text-center text-slate-500 text-xs">Select an incident from the left to view root-cause evidence.</div>
          ) : (
            <>
              {/* Incident Header & Lifecycle Actions */}
              <div className="space-y-3 pb-4 border-b border-slate-800">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span
                      className={`text-[10px] font-bold px-2.5 py-0.5 rounded uppercase ${
                        selectedIncident.severity === 'CRITICAL'
                          ? 'bg-rose-500/20 text-rose-400'
                          : 'bg-amber-500/20 text-amber-400'
                      }`}
                    >
                      {selectedIncident.severity}
                    </span>
                    <span className="text-xs text-slate-400 font-mono">ID: {selectedIncident.id.substring(0, 8)}...</span>
                  </div>

                  {/* Lifecycle transition buttons */}
                  <div className="flex items-center gap-1.5">
                    {selectedIncident.status !== 'INVESTIGATING' && (
                      <button
                        onClick={() => handleStatusChange('INVESTIGATING')}
                        className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-medium"
                      >
                        Investigate
                      </button>
                    )}
                    {selectedIncident.status !== 'ACKNOWLEDGED' && (
                      <button
                        onClick={() => handleStatusChange('ACKNOWLEDGED')}
                        className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-medium"
                      >
                        Acknowledge
                      </button>
                    )}
                    {selectedIncident.status !== 'RESOLVED' && (
                      <button
                        onClick={() => handleStatusChange('RESOLVED')}
                        className="px-2.5 py-1 rounded bg-emerald-600/20 hover:bg-emerald-600/30 text-emerald-300 border border-emerald-500/30 text-xs font-medium"
                      >
                        Resolve
                      </button>
                    )}
                  </div>
                </div>

                <h2 className="text-lg font-bold text-white">{selectedIncident.title}</h2>

                {/* Root Cause Hypothesis Banner */}
                <div className="p-3.5 bg-blue-950/30 border border-blue-800/40 rounded-lg">
                  <span className="text-[10px] uppercase font-bold text-blue-400 block mb-1">
                    Automated Root-Cause Hypothesis
                  </span>
                  <p className="text-xs text-slate-200 leading-relaxed font-medium">
                    {selectedIncident.root_cause_hypothesis}
                  </p>
                </div>
              </div>

              {/* "Why This Incident?" Evidence Section */}
              <div className="space-y-4">
                <div className="flex items-center gap-2 text-sm font-bold text-white">
                  <Sparkles className="w-4 h-4 text-amber-400" />
                  <span>Why This Incident? — Explainability Evidence</span>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
                  <div className="bg-slate-800/60 p-3 rounded-lg border border-slate-700/50">
                    <span className="text-[10px] text-slate-400 block mb-0.5">Confidence Score</span>
                    <span className="text-base font-bold text-emerald-400">
                      {Math.round((selectedIncident.confidence_score || 0.85) * 100)}%
                    </span>
                  </div>

                  <div className="bg-slate-800/60 p-3 rounded-lg border border-slate-700/50">
                    <span className="text-[10px] text-slate-400 block mb-0.5">Baseline Deviation</span>
                    <span className="text-base font-bold text-rose-400">
                      +{selectedIncident.evidence?.baseline_deviation_pct ?? 0}%
                    </span>
                  </div>

                  <div className="bg-slate-800/60 p-3 rounded-lg border border-slate-700/50">
                    <span className="text-[10px] text-slate-400 block mb-0.5">Root Service</span>
                    <span className="text-base font-bold text-purple-300">
                      {selectedIncident.evidence?.root_cause_service || selectedIncident.service}
                    </span>
                  </div>
                </div>

                {/* Salient Distinguishing Terms */}
                {selectedIncident.evidence?.distinguishing_terms && (
                  <div className="space-y-1.5">
                    <span className="text-[11px] font-semibold text-slate-400 uppercase">
                      Top Salient Terms (TF-IDF Weight)
                    </span>
                    <div className="flex flex-wrap gap-1.5">
                      {selectedIncident.evidence.distinguishing_terms.map((t: any, idx: number) => (
                        <span
                          key={idx}
                          className="bg-slate-800 text-slate-300 border border-slate-700 px-2 py-0.5 rounded text-xs font-mono"
                        >
                          {t.term} <span className="text-blue-400 font-semibold">({t.relevance_score})</span>
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {/* Representative Verbatim Logs */}
                {selectedIncident.evidence?.representative_logs && (
                  <div className="space-y-1.5">
                    <span className="text-[11px] font-semibold text-slate-400 uppercase">
                      Representative Verbatim Logs
                    </span>
                    <div className="bg-slate-950 border border-slate-800 p-2.5 rounded-lg space-y-1 font-mono text-[11px] text-slate-300 max-h-40 overflow-y-auto">
                      {selectedIncident.evidence.representative_logs.map((l: string, idx: number) => (
                        <div key={idx} className="truncate hover:text-white transition-colors">
                          {l}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* SRE Troubleshooting Runbook */}
              <div className="space-y-4 pt-4 border-t border-slate-800">
                <div className="flex items-center gap-2 text-sm font-bold text-white">
                  <Terminal className="w-4 h-4 text-emerald-400" />
                  <span>SRE Troubleshooting Runbook ({selectedIncident.troubleshooting?.kb_id || 'KB-GEN-000'})</span>
                </div>

                {selectedIncident.troubleshooting?.steps && (
                  <div className="space-y-3">
                    {selectedIncident.troubleshooting.steps.map((st: any, idx: number) => (
                      <div key={idx} className="bg-slate-800/70 border border-slate-700/60 rounded-lg p-3.5 space-y-2 text-xs">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-white">
                            Step {st.step}: {st.title}
                          </span>
                        </div>

                        {st.command && (
                          <div className="flex items-center justify-between bg-slate-950 p-2 rounded border border-slate-800 font-mono text-emerald-400">
                            <span className="truncate">{st.command}</span>
                            <button
                              onClick={() => copyToClipboard(st.command)}
                              className="text-slate-400 hover:text-white p-1"
                              title="Copy command"
                            >
                              {copiedCmd === st.command ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                            </button>
                          </div>
                        )}

                        <div className="text-slate-400 text-[11px] space-y-0.5">
                          <p><strong>Expected:</strong> {st.expected}</p>
                          <p><strong>Action:</strong> {st.action}</p>
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {selectedIncident.troubleshooting?.suggested_mitigation && (
                  <div className="p-3 bg-amber-950/20 border border-amber-800/40 rounded-lg text-xs text-amber-300">
                    <strong>Suggested SRE Mitigation:</strong> {selectedIncident.troubleshooting.suggested_mitigation}
                  </div>
                )}
              </div>

              {/* Closed-Loop Recovery Verification */}
              <div className="space-y-3 pt-4 border-t border-slate-800">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="text-sm font-bold text-white">Closed-Loop Recovery Verification</h3>
                    <p className="text-xs text-slate-400">Statistically verifies post-mitigation logs against the normal baseline</p>
                  </div>

                  <button
                    onClick={handleVerifyRecovery}
                    disabled={verifying}
                    className="flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-xs transition-colors shadow-md shadow-emerald-600/20 disabled:opacity-50"
                  >
                    <ShieldCheck className="w-4 h-4" />
                    {verifying ? 'Verifying...' : 'Verify Recovery'}
                  </button>
                </div>

                {recoveryNotice && (
                  <div className={`p-3 rounded-lg text-xs font-semibold ${
                    recoveryNotice.includes('RECOVERY CERTIFIED')
                      ? 'bg-emerald-950/30 border border-emerald-500/40 text-emerald-300'
                      : 'bg-rose-950/30 border border-rose-500/40 text-rose-300'
                  }`}>
                    {recoveryNotice}
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
