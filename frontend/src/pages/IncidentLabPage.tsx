import React, { useState, useEffect } from 'react';
import {
  FlaskConical,
  Play,
  RotateCcw,
  CheckCircle2,
  AlertTriangle,
  ChevronRight,
  Terminal,
  Activity,
  Layers,
  Wrench,
  ShieldCheck,
  RefreshCw,
  Server
} from 'lucide-react';
import { api } from '../services/api';

interface ScenarioMeta {
  id: string;
  name: string;
  category: string;
  severity: string;
  services: string[];
  description: string;
}

export const IncidentLabPage: React.FC = () => {
  const [scenarios, setScenarios] = useState<ScenarioMeta[]>([]);
  const [selectedScenarioId, setSelectedScenarioId] = useState<string>('scenario-3-db-starvation');
  const [sampleSize, setSampleSize] = useState<number>(35);
  const [loading, setLoading] = useState<boolean>(true);
  const [running, setRunning] = useState<boolean>(false);
  const [resetting, setResetting] = useState<boolean>(false);
  const [labResult, setLabResult] = useState<any>(null);
  const [notice, setNotice] = useState<string>('');

  useEffect(() => {
    loadScenarios();
  }, []);

  const loadScenarios = async () => {
    try {
      setLoading(true);
      const data = await api.getLabScenarios();
      if (data && data.scenarios) {
        setScenarios(data.scenarios);
        if (data.scenarios.length > 0 && !selectedScenarioId) {
          setSelectedScenarioId(data.scenarios[0].id);
        }
      }
    } catch (err: any) {
      console.error('Failed to load lab scenarios:', err);
      setNotice('Could not load lab catalog.');
    } finally {
      setLoading(false);
    }
  };

  const handleRun = async (scId?: string) => {
    const targetId = scId || selectedScenarioId;
    if (!targetId) return;

    try {
      setRunning(true);
      setNotice('');
      const result = await api.runLabScenario(targetId, sampleSize);
      setLabResult(result);
      setNotice(`Scenario [${targetId}] completed successfully through all 5 phases.`);
    } catch (err: any) {
      console.error('Failed to run lab scenario:', err);
      setNotice('Execution error: ' + (err.message || 'Lab scenario failed'));
    } finally {
      setRunning(false);
    }
  };

  const handleReset = async () => {
    try {
      setResetting(true);
      setNotice('');
      await api.resetLab();
      setLabResult(null);
      setNotice('Lab environment reset to nominal steady-state baseline.');
    } catch (err: any) {
      console.error('Failed to reset lab:', err);
      setNotice('Reset error: ' + (err.message || 'Lab reset failed'));
    } finally {
      setResetting(false);
    }
  };

  const activeScenario = scenarios.find((s) => s.id === selectedScenarioId) || scenarios[0];

  return (
    <div className="p-6 space-y-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 border-b border-gray-800 pb-5">
        <div>
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-rose-500/10 border border-rose-500/30 rounded-xl">
              <FlaskConical className="w-6 h-6 text-rose-400" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-white tracking-tight">Interactive Enterprise Incident Lab</h1>
              <p className="text-sm text-gray-400">
                5-Phase closed-loop incident execution: Baseline → Fault → Detection → Runbook → Recovery
              </p>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={handleReset}
            disabled={resetting || running}
            className="flex items-center gap-2 px-3.5 py-2 bg-gray-800 hover:bg-gray-700 disabled:bg-gray-800 text-gray-300 rounded-lg text-sm font-medium transition"
          >
            <RotateCcw className={`w-4 h-4 ${resetting ? 'animate-spin' : ''}`} /> Reset Lab
          </button>

          <button
            onClick={() => handleRun()}
            disabled={running || resetting}
            className="flex items-center gap-2 px-4 py-2 bg-rose-600 hover:bg-rose-500 disabled:bg-gray-700 text-white rounded-lg text-sm font-semibold transition shadow-lg shadow-rose-950/40"
          >
            <Play className={`w-4 h-4 ${running ? 'animate-spin' : ''}`} />
            {running ? 'Executing Scenario...' : 'Execute 5-Phase Walkthrough'}
          </button>
        </div>
      </div>

      {notice && (
        <div className="p-3 bg-gray-800 border border-gray-700 rounded-lg text-sm text-rose-300 flex items-center justify-between">
          <span>{notice}</span>
          <button onClick={() => setNotice('')} className="text-xs text-gray-400 hover:text-white">Dismiss</button>
        </div>
      )}

      {/* Scenario Selector & Controls */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left: Scenarios List */}
        <div className="p-4 bg-gray-900 border border-gray-800 rounded-2xl space-y-3">
          <div className="flex items-center justify-between pb-2 border-b border-gray-800">
            <span className="text-xs font-semibold text-gray-400 uppercase tracking-wider">
              Scenarios Catalog ({scenarios.length})
            </span>
            <span className="text-xs text-gray-400">Click to Select</span>
          </div>

          <div className="space-y-2 max-h-[520px] overflow-y-auto pr-1">
            {scenarios.map((sc) => {
              const isSelected = sc.id === selectedScenarioId;
              return (
                <div
                  key={sc.id}
                  onClick={() => {
                    setSelectedScenarioId(sc.id);
                  }}
                  className={`p-3 rounded-xl cursor-pointer border transition text-left ${
                    isSelected
                      ? 'bg-rose-950/30 border-rose-500/60 ring-1 ring-rose-500/40'
                      : 'bg-gray-950/60 border-gray-800/80 hover:bg-gray-800/50'
                  }`}
                >
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-[10px] font-mono px-2 py-0.5 rounded font-bold uppercase bg-gray-800 text-gray-300">
                      {sc.category}
                    </span>
                    <span className={`text-[10px] font-mono font-bold ${
                      sc.severity === 'CRITICAL' ? 'text-red-400' : 'text-amber-400'
                    }`}>
                      {sc.severity}
                    </span>
                  </div>
                  <h4 className="text-xs font-bold text-white line-clamp-1">{sc.name}</h4>
                  <p className="text-[11px] text-gray-400 mt-1 line-clamp-2">{sc.description}</p>
                </div>
              );
            })}
          </div>
        </div>

        {/* Right: Active Scenario Info & 5-Phase Flow */}
        <div className="lg:col-span-2 space-y-6">
          {activeScenario && (
            <div className="p-5 bg-gray-900 border border-gray-800 rounded-2xl space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <span className="text-xs font-mono text-rose-400 uppercase tracking-wider">{activeScenario.category}</span>
                  <h2 className="text-lg font-bold text-white mt-0.5">{activeScenario.name}</h2>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-xs text-gray-400">Sample Influx:</span>
                  <select
                    value={sampleSize}
                    onChange={(e) => setSampleSize(Number(e.target.value))}
                    className="bg-gray-950 border border-gray-800 text-xs text-gray-200 rounded px-2.5 py-1"
                  >
                    <option value={20}>20 Events</option>
                    <option value={35}>35 Events (Standard)</option>
                    <option value={50}>50 Events</option>
                  </select>
                </div>
              </div>

              <p className="text-xs text-gray-300 leading-relaxed">{activeScenario.description}</p>

              <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-gray-800/80">
                <span className="text-xs text-gray-400">Target Services:</span>
                {activeScenario.services?.map((svc) => (
                  <span key={svc} className="text-[11px] font-mono px-2 py-0.5 bg-gray-800 text-blue-300 rounded border border-gray-700">
                    {svc}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* 5-Phase Walkthrough Pipeline Cards */}
          <div className="space-y-3">
            <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-wider">
              5-Phase Closed-Loop Incident Lifecycle
            </h3>

            <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
              {/* Phase 1 */}
              <div className={`p-3.5 rounded-xl border ${
                labResult?.phase_1_baseline
                  ? 'bg-emerald-950/20 border-emerald-500/40 text-emerald-300'
                  : 'bg-gray-900 border-gray-800 text-gray-400'
              }`}>
                <div className="flex items-center justify-between mb-1.5">
                  <span className="text-[10px] font-mono font-bold">PHASE 1</span>
                  <Activity className="w-4 h-4" />
                </div>
                <div className="text-xs font-bold text-white">Baseline Profiling</div>
                <p className="text-[10px] text-gray-400 mt-1">Calibrates nominal distribution & TVD drift bounds</p>
                {labResult?.phase_1_baseline && (
                  <div className="mt-2 text-[10px] font-mono text-emerald-400">
                    ✓ Samples: {labResult.phase_1_baseline.baseline_samples || 50}
                  </div>
                )}
              </div>

              {/* Phase 2 */}
              <div className={`p-3.5 rounded-xl border ${
                labResult?.phase_2_injection
                  ? 'bg-red-950/20 border-red-500/40 text-red-300'
                  : 'bg-gray-900 border-gray-800 text-gray-400'
              }`}>
                <div className="flex items-center justify-between mb-1.5">
                  <span className="text-[10px] font-mono font-bold">PHASE 2</span>
                  <AlertTriangle className="w-4 h-4" />
                </div>
                <div className="text-xs font-bold text-white">Fault Injection</div>
                <p className="text-[10px] text-gray-400 mt-1">Simulates synthetic distributed failure pattern</p>
                {labResult?.phase_2_injection && (
                  <div className="mt-2 text-[10px] font-mono text-red-400">
                    ✓ Injected: {labResult.phase_2_injection.injected_count} events
                  </div>
                )}
              </div>

              {/* Phase 3 */}
              <div className={`p-3.5 rounded-xl border ${
                labResult?.phase_3_detection
                  ? 'bg-amber-950/20 border-amber-500/40 text-amber-300'
                  : 'bg-gray-900 border-gray-800 text-gray-400'
              }`}>
                <div className="flex items-center justify-between mb-1.5">
                  <span className="text-[10px] font-mono font-bold">PHASE 3</span>
                  <Layers className="w-4 h-4" />
                </div>
                <div className="text-xs font-bold text-white">ML Detection</div>
                <p className="text-[10px] text-gray-400 mt-1">Isolation Forest & TVD drift classify anomaly</p>
                {labResult?.phase_3_detection && (
                  <div className="mt-2 text-[10px] font-mono text-amber-400">
                    ✓ State: {labResult.phase_3_detection.behavior_state || 'INCIDENT'}
                  </div>
                )}
              </div>

              {/* Phase 4 */}
              <div className={`p-3.5 rounded-xl border ${
                labResult?.phase_4_troubleshooting
                  ? 'bg-blue-950/20 border-blue-500/40 text-blue-300'
                  : 'bg-gray-900 border-gray-800 text-gray-400'
              }`}>
                <div className="flex items-center justify-between mb-1.5">
                  <span className="text-[10px] font-mono font-bold">PHASE 4</span>
                  <Wrench className="w-4 h-4" />
                </div>
                <div className="text-xs font-bold text-white">Runbook Guidance</div>
                <p className="text-[10px] text-gray-400 mt-1">Matches deterministic SRE resolution procedure</p>
                {labResult?.phase_4_troubleshooting && (
                  <div className="mt-2 text-[10px] font-mono text-blue-400">
                    ✓ KB: {labResult.phase_4_troubleshooting.kb_code || 'KB-MATCH'}
                  </div>
                )}
              </div>

              {/* Phase 5 */}
              <div className={`p-3.5 rounded-xl border ${
                labResult?.phase_5_recovery
                  ? 'bg-purple-950/20 border-purple-500/40 text-purple-300'
                  : 'bg-gray-900 border-gray-800 text-gray-400'
              }`}>
                <div className="flex items-center justify-between mb-1.5">
                  <span className="text-[10px] font-mono font-bold">PHASE 5</span>
                  <ShieldCheck className="w-4 h-4" />
                </div>
                <div className="text-xs font-bold text-white">Closed Recovery</div>
                <p className="text-[10px] text-gray-400 mt-1">Statistical post-recovery baseline verification</p>
                {labResult?.phase_5_recovery && (
                  <div className="mt-2 text-[10px] font-mono text-purple-400">
                    ✓ {labResult.phase_5_recovery.recovered ? 'VERIFIED' : 'PENDING'}
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Execution Log Output Window */}
          {labResult && (
            <div className="p-5 bg-gray-900 border border-gray-800 rounded-2xl space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Terminal className="w-4 h-4 text-emerald-400" />
                  <span className="text-xs font-bold text-white font-mono">Execution Telemetry & Results</span>
                </div>
                <span className="text-[11px] font-mono text-emerald-400">
                  Total Runtime: {labResult.execution_time_ms ? `${labResult.execution_time_ms}ms` : 'Instant'}
                </span>
              </div>

              <div className="p-3 bg-gray-950 rounded-xl font-mono text-xs text-gray-300 max-h-72 overflow-y-auto space-y-2 border border-gray-800/80">
                <div className="text-gray-400 border-b border-gray-800 pb-1">
                  [SCENARIO: {labResult.scenario_id}] execution log:
                </div>
                <div>
                  <span className="text-blue-400">[PHASE 1]</span> Baseline Calibrated: Error Rate Mean ={' '}
                  {labResult.phase_1_baseline?.error_rate_mean?.toFixed(4) || '0.0000'} | Drift Threshold ={' '}
                  {labResult.phase_1_baseline?.drift_threshold || '0.25'}
                </div>
                <div>
                  <span className="text-red-400">[PHASE 2]</span> Fault Injected: {labResult.phase_2_injection?.injected_count} synthetic events dispatched to NEXUS live buffer.
                </div>
                <div>
                  <span className="text-amber-400">[PHASE 3]</span> Unsupervised Drift & Anomaly Evaluation:
                  State = <span className="text-white font-bold">{labResult.phase_3_detection?.behavior_state}</span> |
                  Drift Score = {labResult.phase_3_detection?.drift_score?.toFixed(4) || '0.0000'}
                </div>
                <div>
                  <span className="text-cyan-400">[PHASE 4]</span> Runbook Resolution:
                  Rule = {labResult.phase_4_troubleshooting?.rule_name || 'Generic'} ({labResult.phase_4_troubleshooting?.kb_code})
                </div>
                <div className="text-emerald-400 font-semibold">
                  [PHASE 5] Closed-Loop Recovery Verification:{' '}
                  {labResult.phase_5_recovery?.recovered ? 'SUCCESSFUL (Metrics returned within 2σ bounds)' : 'STABILIZING'}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default IncidentLabPage;
