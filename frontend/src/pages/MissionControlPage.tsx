import React, { useState, useEffect } from 'react';
import {
  Activity,
  AlertTriangle,
  Play,
  Square,
  RefreshCw,
  ShieldAlert,
  Zap,
  CheckCircle2,
  Clock,
  ArrowRight,
  TrendingUp,
  Server,
  Database,
  BarChart2,
  Layers,
  FileText,
  Cpu,
  CheckCircle
} from 'lucide-react';
import { api } from '../services/api';
import { Link } from 'react-router-dom';
import { Dataset, DatasetStats } from '../types';

interface MissionControlProps {
  activeDatasetId?: string;
}

export const MissionControlPage: React.FC<MissionControlProps> = ({ activeDatasetId }) => {
  const isLiveMode = !activeDatasetId || activeDatasetId === '__LIVE_OPERATIONS__';

  // Live Mode State
  const [stats, setStats] = useState<any>(null);
  const [nexusStatus, setNexusStatus] = useState<any>(null);
  const [behavior, setBehavior] = useState<any>(null);
  const [incidents, setIncidents] = useState<any[]>([]);
  const [selectedScenario, setSelectedScenario] = useState<string>('DATABASE_CONNECTION_POOL_EXHAUSTION');
  const [actionNotice, setActionNotice] = useState<string>('');
  const [liveLoading, setLiveLoading] = useState<boolean>(true);

  // Dataset Analysis Mode State
  const [dataset, setDataset] = useState<Dataset | null>(null);
  const [datasetStats, setDatasetStats] = useState<DatasetStats | null>(null);
  const [datasetIncidents, setDatasetIncidents] = useState<any[]>([]);
  const [datasetLoading, setDatasetLoading] = useState<boolean>(false);

  // Load Live Mode Data
  const loadLiveData = async () => {
    try {
      const [liveStats, nex, behav, incs] = await Promise.all([
        api.getLiveStats().catch(() => null),
        api.getNexusStatus().catch(() => null),
        api.classifyBehavior(undefined, 40).catch(() => null),
        api.getIncidents({ limit: 5 }).catch(() => [])
      ]);
      setStats(liveStats);
      setNexusStatus(nex);
      setBehavior(behav);
      setIncidents(incs || []);
    } catch (err) {
      console.error('Failed to load mission control live data', err);
    } finally {
      setLiveLoading(false);
    }
  };

  // Load Dataset Analysis Data
  const loadDatasetData = async (id: string) => {
    setDatasetLoading(true);
    try {
      const [ds, st, incs] = await Promise.all([
        api.getDataset(id).catch(() => null),
        api.getDatasetStats(id).catch(() => null),
        api.getIncidents({ dataset_id: id, limit: 5 }).catch(() => [])
      ]);
      setDataset(ds);
      setDatasetStats(st);
      setDatasetIncidents(incs || []);
    } catch (err) {
      console.error('Failed to load dataset analysis data', err);
    } finally {
      setDatasetLoading(false);
    }
  };

  useEffect(() => {
    if (isLiveMode) {
      loadLiveData();
      const interval = setInterval(loadLiveData, 3000);
      return () => clearInterval(interval);
    } else if (activeDatasetId) {
      loadDatasetData(activeDatasetId);
    }
  }, [activeDatasetId, isLiveMode]);

  const handleStartNexus = async () => {
    try {
      await api.startNexus(5.0, 'NORMAL');
      setActionNotice('NEXUS traffic generator started at 5.0 events/s');
      loadLiveData();
    } catch (e: any) {
      setActionNotice(`Error: ${e.message}`);
    }
  };

  const handleStopNexus = async () => {
    try {
      await api.stopNexus();
      setActionNotice('NEXUS traffic generator stopped');
      loadLiveData();
    } catch (e: any) {
      setActionNotice(`Error: ${e.message}`);
    }
  };

  const handleInjectScenario = async () => {
    try {
      await api.setNexusScenario(selectedScenario, 45);
      setActionNotice(`Injected failure scenario: ${selectedScenario} (45s duration)`);
      loadLiveData();
    } catch (e: any) {
      setActionNotice(`Error: ${e.message}`);
    }
  };

  const handleCorrelate = async () => {
    try {
      const res = await api.triggerCorrelation(isLiveMode ? undefined : activeDatasetId, 80);
      setActionNotice(`Correlated ${res.correlated_candidates_count} new Incident Candidates`);
      if (isLiveMode) loadLiveData();
      else if (activeDatasetId) loadDatasetData(activeDatasetId);
    } catch (e: any) {
      setActionNotice(`Error: ${e.message}`);
    }
  };

  // Status badge styling
  const state = behavior?.behavior_state || 'NORMAL';
  const stateColorMap: Record<string, { bg: string; text: string; border: string }> = {
    NORMAL: { bg: 'bg-emerald-500/10', text: 'text-emerald-400', border: 'border-emerald-500/30' },
    INCIDENT_CANDIDATE: { bg: 'bg-rose-500/10', text: 'text-rose-400', border: 'border-rose-500/30' },
    ELEVATED_ERROR: { bg: 'bg-amber-500/10', text: 'text-amber-400', border: 'border-amber-500/30' },
    RECOVERING: { bg: 'bg-cyan-500/10', text: 'text-cyan-400', border: 'border-cyan-500/30' },
    ABNORMAL_SERVICE: { bg: 'bg-purple-500/10', text: 'text-purple-400', border: 'border-purple-500/30' },
    EMERGING_UNUSUAL_PATTERN: { bg: 'bg-blue-500/10', text: 'text-blue-400', border: 'border-blue-500/30' },
    INSUFFICIENT_EVIDENCE: { bg: 'bg-slate-500/10', text: 'text-slate-400', border: 'border-slate-500/30' }
  };
  const badge = stateColorMap[state] || stateColorMap.NORMAL;

  // MICROSERVICES HEALTH GRID (Live Mode)
  const microservices = [
    { name: 'auth-service', role: 'Authentication & Tokens', port: '8001' },
    { name: 'order-service', role: 'Cart & Order Placement', port: '8002' },
    { name: 'payment-service', role: 'Payment Intent Processing', port: '8003' },
    { name: 'db-service', role: 'PostgreSQL Pool & Storage', port: '5432' },
    { name: 'api-gateway', role: 'Ingress Routing & Proxy', port: '8000' }
  ];

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm">
        <div>
          <div className="flex items-center gap-3">
            <div className={`w-10 h-10 rounded-lg flex items-center justify-center font-bold ${
              isLiveMode ? 'bg-blue-600/20 text-blue-400' : 'bg-emerald-600/20 text-emerald-400'
            }`}>
              {isLiveMode ? <Zap className="w-6 h-6" /> : <Database className="w-6 h-6" />}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-xl font-bold text-white tracking-tight">
                  {isLiveMode ? 'Mission Control — Live Operations' : `Mission Control — Dataset Analysis`}
                </h1>
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold tracking-wider uppercase border ${
                  isLiveMode
                    ? 'bg-rose-500/10 text-rose-400 border-rose-500/30 animate-pulse'
                    : 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                }`}>
                  {isLiveMode ? '🔴 LIVE STREAM' : 'STATIC DATASET'}
                </span>
              </div>
              <p className="text-xs text-slate-400">
                {isLiveMode
                  ? 'Real-time telemetry, live ingestion buffers, microservice health and interactive fault injection.'
                  : `Full-scope forensic inspection and machine learning intelligence for '${dataset?.name || 'Dataset'}'.`}
              </p>
            </div>
          </div>
        </div>

        {/* Global State Indicator */}
        {isLiveMode ? (
          <div className={`flex items-center gap-3 px-4 py-2.5 rounded-lg border ${badge.bg} ${badge.border}`}>
            <Activity className={`w-5 h-5 ${badge.text} ${state === 'INCIDENT_CANDIDATE' ? 'animate-pulse' : ''}`} />
            <div>
              <span className="text-[10px] uppercase font-semibold text-slate-400 block tracking-wider">System Behavior State</span>
              <span className={`text-sm font-bold ${badge.text}`}>{state.replace(/_/g, ' ')}</span>
            </div>
          </div>
        ) : (
          <div className="flex items-center gap-3 px-4 py-2.5 rounded-lg border bg-slate-800/80 border-slate-700">
            <FileText className="w-5 h-5 text-blue-400" />
            <div>
              <span className="text-[10px] uppercase font-semibold text-slate-400 block tracking-wider">Dataset Scope</span>
              <span className="text-sm font-bold text-slate-200">{dataset?.total_lines ?? 0} Total Records</span>
            </div>
          </div>
        )}
      </div>

      {actionNotice && (
        <div className="bg-blue-900/30 border border-blue-500/30 text-blue-300 px-4 py-2 rounded-lg text-xs flex items-center justify-between">
          <span>{actionNotice}</span>
          <button onClick={() => setActionNotice('')} className="hover:text-white">✕</button>
        </div>
      )}

      {/* ========================================================= */}
      {/* MODE 1: LIVE OPERATIONS MODE                              */}
      {/* ========================================================= */}
      {isLiveMode ? (
        <>
          {/* Real-time Telemetry Row */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
              <div className="flex items-center justify-between text-slate-400 mb-1">
                <span className="text-xs font-medium">Ingestion Velocity</span>
                <TrendingUp className="w-4 h-4 text-emerald-400" />
              </div>
              <div className="text-2xl font-bold text-white">
                {liveLoading ? <span className="inline-block w-16 h-6 bg-slate-800 rounded animate-pulse align-middle" /> : (
                  <>{stats?.events_per_sec ?? 0} <span className="text-xs font-normal text-slate-400">eps</span></>
                )}
              </div>
              <span className="text-[11px] text-slate-500">Rolling 5-second throughput</span>
            </div>

            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
              <div className="flex items-center justify-between text-slate-400 mb-1">
                <span className="text-xs font-medium">Buffer Fill</span>
                <Server className="w-4 h-4 text-blue-400" />
              </div>
              <div className="text-2xl font-bold text-white">
                {liveLoading ? <span className="inline-block w-24 h-6 bg-slate-800 rounded animate-pulse align-middle" /> : (
                  <>{stats?.buffer_size ?? 0} <span className="text-xs font-normal text-slate-400">/ {stats?.buffer_capacity ?? 2000}</span></>
                )}
              </div>
              <span className="text-[11px] text-slate-500">In-memory circular queue</span>
            </div>

            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
              <div className="flex items-center justify-between text-slate-400 mb-1">
                <span className="text-xs font-medium">Error Frequency</span>
                <AlertTriangle className="w-4 h-4 text-rose-400" />
              </div>
              <div className="text-2xl font-bold text-rose-400">
                {liveLoading ? <span className="inline-block w-16 h-6 bg-slate-800 rounded animate-pulse align-middle" /> : (
                  <>{stats?.error_count ?? 0} <span className="text-xs font-normal text-slate-400">errors</span></>
                )}
              </div>
              <span className="text-[11px] text-slate-500">Active error concentration</span>
            </div>

            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
              <div className="flex items-center justify-between text-slate-400 mb-1">
                <span className="text-xs font-medium">NEXUS Simulator</span>
                <Zap className="w-4 h-4 text-amber-400" />
              </div>
              <div className="text-base font-bold text-white truncate">
                {nexusStatus?.running ? (
                  <span className="text-emerald-400 flex items-center gap-1.5 text-sm">
                    <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping" />
                    Active ({nexusStatus.current_scenario})
                  </span>
                ) : (
                  <span className="text-slate-400 text-sm">Standby</span>
                )}
              </div>
              <span className="text-[11px] text-slate-500">{nexusStatus?.events_emitted ?? 0} total events emitted</span>
            </div>
          </div>

          {/* Microservices Health Grid */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white tracking-wide uppercase">Operational Microservices Fleet</h2>
              <span className="text-xs text-slate-400">5 active monitored services</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-5 gap-3">
              {microservices.map((svc) => {
                const isAffected = behavior?.affected_services?.includes(svc.name);
                return (
                  <div
                    key={svc.name}
                    className={`p-3 rounded-lg border transition-all ${
                      isAffected
                        ? 'bg-rose-950/40 border-rose-500/40'
                        : 'bg-slate-800/60 border-slate-700/60'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-xs font-bold text-slate-200">{svc.name}</span>
                      <span className={`w-2 h-2 rounded-full ${isAffected ? 'bg-rose-400 animate-ping' : 'bg-emerald-400'}`} />
                    </div>
                    <p className="text-[10px] text-slate-400 truncate">{svc.role}</p>
                    <div className="mt-2 flex items-center justify-between text-[10px]">
                      <span className="text-slate-500">Port {svc.port}</span>
                      <span className={`font-semibold ${isAffected ? 'text-rose-400' : 'text-emerald-400'}`}>
                        {isAffected ? 'DEGRADED' : 'NOMINAL'}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Quick Action Control Bar */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm space-y-4">
            <h2 className="text-sm font-semibold text-white tracking-wide uppercase">Operational Controls & Fault Injection</h2>
            <div className="flex flex-wrap items-center gap-3">
              {nexusStatus?.running ? (
                <button
                  onClick={handleStopNexus}
                  className="flex items-center gap-2 px-3.5 py-2 rounded-lg bg-rose-600/20 text-rose-400 border border-rose-500/30 text-xs font-medium hover:bg-rose-600/30 transition-colors"
                >
                  <Square className="w-3.5 h-3.5" /> Stop NEXUS
                </button>
              ) : (
                <button
                  onClick={handleStartNexus}
                  className="flex items-center gap-2 px-3.5 py-2 rounded-lg bg-emerald-600/20 text-emerald-400 border border-emerald-500/30 text-xs font-medium hover:bg-emerald-600/30 transition-colors"
                >
                  <Play className="w-3.5 h-3.5" /> Start NEXUS Generator
                </button>
              )}

              <div className="h-4 w-[1px] bg-slate-800" />

              {/* Scenario selector */}
              <select
                value={selectedScenario}
                onChange={(e) => setSelectedScenario(e.target.value)}
                className="bg-slate-800 text-xs text-slate-200 border border-slate-700 rounded-lg px-3 py-2 outline-none"
              >
                <option value="DATABASE_CONNECTION_POOL_EXHAUSTION">Database Connection Pool Exhaustion</option>
                <option value="PAYMENT_GATEWAY_OUTAGE">Payment Gateway PSP Outage</option>
                <option value="AUTH_BRUTE_FORCE_ATTACK">Auth Brute Force & Credential Stuffing</option>
                <option value="INVENTORY_RACE_CONDITION">Flash-Sale Inventory Race Condition</option>
                <option value="API_LATENCY_BURST">API Gateway Latency Burst</option>
                <option value="NORMAL">Steady Normal Baseline Traffic</option>
              </select>

              <button
                onClick={handleInjectScenario}
                className="flex items-center gap-2 px-3.5 py-2 rounded-lg bg-amber-600/20 text-amber-400 border border-amber-500/30 text-xs font-medium hover:bg-amber-600/30 transition-colors"
              >
                <ShieldAlert className="w-3.5 h-3.5" /> Inject Scenario
              </button>

              <button
                onClick={handleCorrelate}
                className="flex items-center gap-2 px-3.5 py-2 rounded-lg bg-blue-600/20 text-blue-400 border border-blue-500/30 text-xs font-medium hover:bg-blue-600/30 transition-colors"
              >
                <RefreshCw className="w-3.5 h-3.5" /> Trigger Anomaly Correlation
              </button>
            </div>
          </div>

          {/* Active Incidents & Behavior Diagnostic */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 lg:col-span-1 space-y-3">
              <h2 className="text-sm font-semibold text-white tracking-wide uppercase">Behavior State Rationale</h2>
              <div className="p-3.5 bg-slate-800/60 rounded-lg border border-slate-700/60">
                <span className="text-[10px] uppercase font-semibold text-slate-400 block mb-1">Diagnostic Summary</span>
                <p className="text-xs text-slate-200 leading-relaxed">
                  {behavior?.summary || 'Observing live stream for statistical anomalies and distribution shifts.'}
                </p>
              </div>

              <div className="space-y-2 pt-2 text-xs">
                <div className="flex justify-between text-slate-400">
                  <span>Drift Deviation Score:</span>
                  <span className="font-semibold text-white">{behavior?.drift_score ?? 0}</span>
                </div>
                <div className="flex justify-between text-slate-400">
                  <span>Current Error Rate:</span>
                  <span className="font-semibold text-white">{((behavior?.current_error_rate ?? 0) * 100).toFixed(1)}%</span>
                </div>
                <div className="flex justify-between text-slate-400">
                  <span>Baseline Error Rate:</span>
                  <span className="font-semibold text-white">{((behavior?.baseline_error_rate ?? 0.01) * 100).toFixed(1)}%</span>
                </div>
                <div className="flex justify-between text-slate-400">
                  <span>Classification Confidence:</span>
                  <span className="font-semibold text-emerald-400">{((behavior?.confidence ?? 1.0) * 100).toFixed(0)}%</span>
                </div>
              </div>

              <div className="pt-2">
                <Link
                  to="/baselines"
                  className="text-xs text-blue-400 hover:text-blue-300 font-medium flex items-center gap-1"
                >
                  View Detailed Behavioral Baselines <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>
            </div>

            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 lg:col-span-2 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-white tracking-wide uppercase">Active Incident Candidates</h2>
                <Link to="/incidents" className="text-xs text-blue-400 hover:text-blue-300 font-medium flex items-center gap-1">
                  View All <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>

              {incidents && incidents.length > 0 ? (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs text-slate-300">
                    <thead className="text-[11px] uppercase bg-slate-800/80 text-slate-400">
                      <tr>
                        <th className="py-2.5 px-3 rounded-l">Severity</th>
                        <th className="py-2.5 px-3">Title / Root Cause</th>
                        <th className="py-2.5 px-3">Service</th>
                        <th className="py-2.5 px-3">Status</th>
                        <th className="py-2.5 px-3 rounded-r">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800">
                      {incidents.map((inc) => (
                        <tr key={inc.id} className="hover:bg-slate-800/40 transition-colors">
                          <td className="py-2.5 px-3">
                            <span
                              className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                                inc.severity === 'CRITICAL'
                                  ? 'bg-rose-500/20 text-rose-400'
                                  : inc.severity === 'HIGH'
                                  ? 'bg-amber-500/20 text-amber-400'
                                  : 'bg-blue-500/20 text-blue-400'
                              }`}
                            >
                              {inc.severity}
                            </span>
                          </td>
                          <td className="py-2.5 px-3 font-medium text-white max-w-xs truncate">{inc.title}</td>
                          <td className="py-2.5 px-3 text-slate-400">{inc.service}</td>
                          <td className="py-2.5 px-3">
                            <span className="text-[10px] font-semibold text-slate-300 bg-slate-800 px-2 py-0.5 rounded">
                              {inc.status}
                            </span>
                          </td>
                          <td className="py-2.5 px-3">
                            <Link
                              to={`/incidents?selected=${inc.id}`}
                              className="text-xs text-blue-400 hover:text-blue-300 font-semibold"
                            >
                              Investigate →
                            </Link>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="p-8 text-center bg-slate-800/30 rounded-lg border border-dashed border-slate-700 text-slate-400 text-xs">
                  <CheckCircle2 className="w-8 h-8 text-emerald-400 mx-auto mb-2" />
                  <span>No active incident candidates detected. System operational distributions are healthy.</span>
                </div>
              )}
            </div>
          </div>
        </>
      ) : (
        /* ========================================================= */
        /* MODE 2: DATASET ANALYSIS MODE (Bug 01 Fix)                */
        /* ========================================================= */
        <>
          {/* Static Dataset Metric Cards */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
              <div className="flex items-center justify-between text-slate-400 mb-1">
                <span className="text-xs font-medium">Total Ingested Logs</span>
                <Database className="w-4 h-4 text-blue-400" />
              </div>
              <div className="text-2xl font-bold text-white">{dataset?.total_lines ?? 0}</div>
              <span className="text-[11px] text-slate-500">
                {dataset?.parsed_count ?? 0} parsed, {dataset?.malformed_count ?? 0} malformed
              </span>
            </div>

            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
              <div className="flex items-center justify-between text-slate-400 mb-1">
                <span className="text-xs font-medium">Severity Failures</span>
                <AlertTriangle className="w-4 h-4 text-rose-400" />
              </div>
              <div className="text-2xl font-bold text-rose-400">
                {((datasetStats?.level_counts?.['ERROR'] ?? 0) + (datasetStats?.level_counts?.['CRITICAL'] ?? 0))}
              </div>
              <span className="text-[11px] text-slate-500">
                {dataset?.total_lines
                  ? (((((datasetStats?.level_counts?.['ERROR'] ?? 0) + (datasetStats?.level_counts?.['CRITICAL'] ?? 0)) / dataset.total_lines) * 100).toFixed(1))
                  : 0}% failure concentration
              </span>
            </div>

            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
              <div className="flex items-center justify-between text-slate-400 mb-1">
                <span className="text-xs font-medium">Clusters Discovered</span>
                <Layers className="w-4 h-4 text-purple-400" />
              </div>
              <div className="text-2xl font-bold text-white">
                {datasetStats?.cluster_count ?? 0}
              </div>
              <span className="text-[11px] text-slate-500">K-Means / DBSCAN partitions</span>
            </div>

            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
              <div className="flex items-center justify-between text-slate-400 mb-1">
                <span className="text-xs font-medium">Incident Candidates</span>
                <ShieldAlert className="w-4 h-4 text-amber-400" />
              </div>
              <div className="text-2xl font-bold text-amber-400">
                {datasetIncidents.length}
              </div>
              <span className="text-[11px] text-slate-500">Correlated failure candidates</span>
            </div>
          </div>

          {/* Forensic Breakdown Grid */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Severity Distribution */}
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
              <h2 className="text-sm font-semibold text-white tracking-wide uppercase flex items-center gap-2">
                <BarChart2 className="w-4 h-4 text-blue-400" />
                Severity Breakdown
              </h2>
              <div className="space-y-3">
                {['INFO', 'WARN', 'ERROR', 'CRITICAL'].map((lvl) => {
                  const count = datasetStats?.level_counts?.[lvl] ?? 0;
                  const total = dataset?.total_lines || 1;
                  const pct = Math.round((count / total) * 100);
                  const color =
                    lvl === 'CRITICAL' ? 'bg-rose-500' :
                    lvl === 'ERROR' ? 'bg-amber-500' :
                    lvl === 'WARN' ? 'bg-yellow-500' : 'bg-emerald-500';
                  return (
                    <div key={lvl} className="space-y-1">
                      <div className="flex justify-between text-xs text-slate-300">
                        <span className="font-semibold">{lvl}</span>
                        <span>{count} ({pct}%)</span>
                      </div>
                      <div className="w-full bg-slate-800 h-2 rounded-full overflow-hidden">
                        <div className={`h-full ${color}`} style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Extracted Services Fleet */}
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
              <h2 className="text-sm font-semibold text-white tracking-wide uppercase flex items-center gap-2">
                <Cpu className="w-4 h-4 text-purple-400" />
                Microservice Distribution
              </h2>
              {datasetStats?.service_counts && Object.keys(datasetStats.service_counts).length > 0 ? (
                <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
                  {Object.entries(datasetStats.service_counts).map(([svc, count]: any) => (
                    <div key={svc} className="flex justify-between items-center text-xs p-2 bg-slate-800/60 rounded border border-slate-700/60">
                      <span className="font-mono text-slate-300 truncate max-w-[150px]">{svc}</span>
                      <span className="font-semibold text-slate-200 bg-slate-700/80 px-2 py-0.5 rounded text-[11px]">{count} logs</span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-500 italic py-6 text-center">Service breakdown pending extraction.</p>
              )}
            </div>

            {/* ML Status & Navigation Actions */}
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
              <h2 className="text-sm font-semibold text-white tracking-wide uppercase flex items-center gap-2">
                <Zap className="w-4 h-4 text-emerald-400" />
                Machine Learning Status
              </h2>

              <div className="space-y-2 text-xs">
                <div className="p-3 bg-slate-800/60 rounded border border-slate-700/60 flex justify-between items-center">
                  <span className="text-slate-400">Clustering Engine</span>
                  <span className="text-emerald-400 font-semibold flex items-center gap-1">
                    <CheckCircle className="w-3.5 h-3.5" /> Ready for Execution
                  </span>
                </div>
                <div className="p-3 bg-slate-800/60 rounded border border-slate-700/60 flex justify-between items-center">
                  <span className="text-slate-400">Anomaly Contamination</span>
                  <span className="text-amber-400 font-semibold">10% Suspicious Threshold</span>
                </div>
                <div className="p-3 bg-slate-800/60 rounded border border-slate-700/60 flex justify-between items-center">
                  <span className="text-slate-400">Replay Studio</span>
                  <span className="text-blue-400 font-semibold">Offline Replay Available</span>
                </div>
              </div>

              <div className="pt-2 flex flex-col gap-2">
                <Link
                  to="/ml-lab"
                  className="w-full text-center py-2 px-3 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-xs font-semibold transition"
                >
                  Open ML Execution Lab 2.0 →
                </Link>
                <Link
                  to="/replay"
                  className="w-full text-center py-2 px-3 bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 rounded-lg text-xs font-semibold transition"
                >
                  Launch Incident Replay Studio →
                </Link>
              </div>
            </div>
          </div>

          {/* Associated Incidents in Dataset */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white tracking-wide uppercase">Historical Incident Candidates in this Dataset</h2>
              <button
                onClick={handleCorrelate}
                className="flex items-center gap-1.5 text-xs text-blue-400 hover:text-blue-300 font-semibold"
              >
                <RefreshCw className="w-3.5 h-3.5" /> Re-correlate Dataset Incidents
              </button>
            </div>

            {datasetIncidents && datasetIncidents.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs text-slate-300">
                  <thead className="text-[11px] uppercase bg-slate-800/80 text-slate-400">
                    <tr>
                      <th className="py-2.5 px-3 rounded-l">Severity</th>
                      <th className="py-2.5 px-3">Title / Cascading Service Failure</th>
                      <th className="py-2.5 px-3">Primary Service</th>
                      <th className="py-2.5 px-3">Status</th>
                      <th className="py-2.5 px-3 rounded-r">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {datasetIncidents.map((inc) => (
                      <tr key={inc.id} className="hover:bg-slate-800/40 transition-colors">
                        <td className="py-2.5 px-3">
                          <span
                            className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                              inc.severity === 'CRITICAL'
                                ? 'bg-rose-500/20 text-rose-400'
                                : inc.severity === 'HIGH'
                                ? 'bg-amber-500/20 text-amber-400'
                                : 'bg-blue-500/20 text-blue-400'
                            }`}
                          >
                            {inc.severity}
                          </span>
                        </td>
                        <td className="py-2.5 px-3 font-medium text-white max-w-xs truncate">{inc.title}</td>
                        <td className="py-2.5 px-3 text-slate-400">{inc.service}</td>
                        <td className="py-2.5 px-3">
                          <span className="text-[10px] font-semibold text-slate-300 bg-slate-800 px-2 py-0.5 rounded">
                            {inc.status}
                          </span>
                        </td>
                        <td className="py-2.5 px-3">
                          <Link
                            to={`/incidents?selected=${inc.id}`}
                            className="text-xs text-blue-400 hover:text-blue-300 font-semibold"
                          >
                            Investigate Candidate →
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="p-8 text-center bg-slate-800/30 rounded-lg border border-dashed border-slate-700 text-slate-400 text-xs">
                <CheckCircle2 className="w-8 h-8 text-emerald-400 mx-auto mb-2" />
                <span>No correlated incident candidates for this dataset yet. Click 'Re-correlate Dataset Incidents' to analyze patterns.</span>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
};
