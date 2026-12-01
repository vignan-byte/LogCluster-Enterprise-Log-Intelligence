import React, { useState, useEffect, useRef } from 'react';
import { api } from '../services/api';
import { AnomalyDetectionResult, AnomalyEvent } from '../types';
import { BackgroundJobBanner } from '../components/BackgroundJobBanner';
import { BackgroundJobState, pollJobUntilTerminal } from '../utils/jobPoller';
import { AlertTriangle, ShieldAlert, Play, Settings2, Info, CheckCircle2, ChevronRight } from 'lucide-react';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts';

interface AnomalyDetectionPageProps {
  activeDatasetId: string;
}

export const AnomalyDetectionPage: React.FC<AnomalyDetectionPageProps> = ({ activeDatasetId }) => {
  const [anomalyResult, setAnomalyResult] = useState<AnomalyDetectionResult | null>(null);
  const [selectedEvent, setSelectedEvent] = useState<AnomalyEvent | null>(null);
  const [isRunning, setIsRunning] = useState<boolean>(false);
  const [statusMsg, setStatusMsg] = useState<string>('');
  const [activeJob, setActiveJob] = useState<BackgroundJobState | null>(null);
  const pollAbortRef = useRef<AbortController | null>(null);

  // Form config
  const [algorithm, setAlgorithm] = useState<string>('isolation_forest');
  const [contamination, setContamination] = useState<number>(0.05);
  const [nNeighbors, setNNeighbors] = useState<number>(20);

  const loadData = () => {
    if (!activeDatasetId) return;
    api.getTopAnomalies(activeDatasetId, 50)
      .then((data) => {
        if (data && data.items && data.items.length > 0) {
          setAnomalyResult({
            dataset_id: activeDatasetId,
            algorithm: data.algorithm,
            total_events: data.metrics?.total_events || 0,
            anomalies_detected: data.total_anomalies,
            anomaly_percentage: data.metrics?.anomaly_percentage || 0,
            score_threshold: data.metrics?.score_threshold || 0,
            execution_time_ms: 0,
            top_anomalies: data.items,
            severity_breakdown: {},
            service_breakdown: {},
          });
          setSelectedEvent(data.items[0]);
        }
      })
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

  const trackAnomalyJob = async (jobId: string) => {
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
        const data = await api.getTopAnomalies(activeDatasetId, 50);
        if (data && data.items) {
          setAnomalyResult({
            dataset_id: activeDatasetId,
            experiment_id: data.experiment_id,
            algorithm: data.algorithm,
            total_events: data.metrics?.total_events || 0,
            anomalies_detected: data.total_anomalies,
            anomaly_percentage: data.metrics?.anomaly_percentage || 0,
            score_threshold: data.metrics?.score_threshold || 0,
            execution_time_ms: data.execution_time_ms || 0,
            top_anomalies: data.items,
            severity_breakdown: data.severity_breakdown || {},
            service_breakdown: data.service_breakdown || {},
          });
          if (data.items.length > 0) setSelectedEvent(data.items[0]);
        }
        setStatusMsg(`Detected ${data?.total_anomalies ?? 0} anomalies!`);
      } else if (terminal.status === 'FAILED') {
        setStatusMsg(`Detection failed: ${terminal.error || terminal.message || 'Unknown error'}`);
      } else if (terminal.status === 'CANCELLED') {
        setStatusMsg('Anomaly detection job was cancelled.');
      }
    } catch (err: any) {
      if (err?.name !== 'AbortError') {
        setStatusMsg(`Job tracking error: ${err.message}`);
      }
    } finally {
      setIsRunning(false);
    }
  };

  const handleRunDetection = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeDatasetId || isRunning) return;

    setIsRunning(true);
    setStatusMsg(`Submitting ${algorithm.toUpperCase()} anomaly detection job...`);

    try {
      const queued = await api.runAnomalyDetection(
        activeDatasetId,
        {
          algorithm,
          contamination,
          n_neighbors: nNeighbors,
          max_features: 1000,
          random_state: 42,
        },
        true
      );
      setActiveJob({
        job_id: queued.job_id,
        dataset_id: activeDatasetId,
        task_type: 'ANOMALY_DETECTION',
        status: 'QUEUED',
        progress: 0,
        phase: 'Queued in job queue',
      });
      await trackAnomalyJob(queued.job_id);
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
      await trackAnomalyJob(retried.job_id);
    } catch (err: any) {
      setStatusMsg(`Retry error: ${err.message}`);
    }
  };

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div>
        <h2 className="text-xl font-bold text-slate-100 tracking-tight flex items-center gap-2">
          <AlertTriangle className="w-5 h-5 text-rose-400" />
          <span>Anomaly Detection Center</span>
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Detect rare operational failures, malicious requests, and atypical event sequences using unsupervised tree and density algorithms.
        </p>
      </div>

      {/* Statistical Caveat Banner */}
      <div className="bg-amber-950/20 border border-amber-800/40 rounded-xl p-4 flex items-start gap-3">
        <Info className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
        <div className="text-xs space-y-1">
          <p className="font-semibold text-amber-300">Statistical Anomaly vs Security Incident Notice</p>
          <p className="text-slate-300 leading-relaxed">
            Unsupervised models identify events whose feature representations diverge significantly from the baseline distribution.
            An unusual event may be benign (e.g. rare system configuration changes), and a frequent event could still be malicious.
            Investigate high-scoring events in context before taking automated remediation actions.
          </p>
        </div>
      </div>

      {/* Model Parameters Form */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
        <form onSubmit={handleRunDetection} className="space-y-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-200 border-b border-slate-800 pb-3">
            <Settings2 className="w-4 h-4 text-rose-400" />
            <span>Detection Hyperparameters</span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
            {/* Algorithm */}
            <div className="space-y-1">
              <label className="font-medium text-slate-300">Detection Model</label>
              <select
                value={algorithm}
                onChange={(e) => setAlgorithm(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-lg p-2 focus:ring-1 focus:ring-rose-500 focus:outline-none"
              >
                <option value="isolation_forest">Isolation Forest (Tree Partitioning)</option>
                <option value="lof">Local Outlier Factor (LOF Density)</option>
              </select>
            </div>

            {/* Contamination */}
            <div className="space-y-1">
              <label className="font-medium text-slate-300">Expected Contamination Rate</label>
              <input
                type="number"
                step="0.01"
                min="0.01"
                max="0.25"
                value={contamination}
                onChange={(e) => setContamination(Number(e.target.value))}
                className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-lg p-2 focus:outline-none font-mono"
              />
            </div>

            {/* LOF Neighbors (if LOF) */}
            {algorithm === 'lof' ? (
              <div className="space-y-1">
                <label className="font-medium text-slate-300">Number of Neighbors (k)</label>
                <input
                  type="number"
                  min="5"
                  max="100"
                  value={nNeighbors}
                  onChange={(e) => setNNeighbors(Number(e.target.value))}
                  className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-lg p-2 focus:outline-none font-mono"
                />
              </div>
            ) : (
              <div className="flex items-end">
                <button
                  type="submit"
                  disabled={isRunning}
                  className="w-full bg-rose-600 hover:bg-rose-500 disabled:opacity-50 text-white font-semibold py-2 px-4 rounded-lg flex items-center justify-center gap-2 transition shadow-sm"
                >
                  <Play className="w-4 h-4 fill-current" />
                  <span>{isRunning ? 'Analyzing Events...' : 'Run Anomaly Detection'}</span>
                </button>
              </div>
            )}

            {algorithm === 'lof' && (
              <div className="flex items-end sm:col-span-3">
                <button
                  type="submit"
                  disabled={isRunning}
                  className="w-full bg-rose-600 hover:bg-rose-500 disabled:opacity-50 text-white font-semibold py-2 px-4 rounded-lg flex items-center justify-center gap-2 transition shadow-sm"
                >
                  <Play className="w-4 h-4 fill-current" />
                  <span>{isRunning ? 'Analyzing Events...' : 'Run Anomaly Detection'}</span>
                </button>
              </div>
            )}
          </div>

          <BackgroundJobBanner
            job={activeJob}
            statusMessage={statusMsg}
            onCancel={handleCancelActiveJob}
            onRetry={handleRetryActiveJob}
          />
        </form>
      </div>

      {/* Main Investigation Split View */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Ranked Anomalies List (Left 7 Cols) */}
        <div className="lg:col-span-7 bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
          <div className="p-4 border-b border-slate-800 flex items-center justify-between">
            <h4 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
              <span>Ranked Suspicious Events</span>
              {anomalyResult && (
                <span className="text-xs bg-rose-950 text-rose-400 border border-rose-800 px-2 py-0.5 rounded-full font-bold">
                  {anomalyResult.anomalies_detected} flagged
                </span>
              )}
            </h4>
            <span className="text-xs text-slate-400">Sorted by score</span>
          </div>

          <div className="divide-y divide-slate-800/60 max-h-[550px] overflow-y-auto">
            {!anomalyResult || anomalyResult.top_anomalies.length === 0 ? (
              <div className="py-16 text-center text-slate-500 text-xs">
                No anomalies detected yet. Click "Run Anomaly Detection" above to evaluate records.
              </div>
            ) : (
              anomalyResult.top_anomalies.map((anom) => {
                const isSelected = selectedEvent?.id === anom.id;
                return (
                  <div
                    key={anom.id}
                    onClick={() => setSelectedEvent(anom)}
                    className={`p-3.5 hover:bg-slate-800/60 cursor-pointer transition flex items-start justify-between gap-3 ${
                      isSelected ? 'bg-blue-600/10 border-l-4 border-blue-500' : ''
                    }`}
                  >
                    <div className="space-y-1 flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-semibold text-slate-300">#{anom.line_number}</span>
                        <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-rose-950 text-rose-300 border border-rose-800">
                          {anom.level}
                        </span>
                        <span className="text-xs text-slate-400 font-medium truncate max-w-[130px]">
                          {anom.service}
                        </span>
                        <span className="text-[10px] font-mono text-slate-500">
                          {anom.outlier_type}
                        </span>
                      </div>
                      <p className="text-xs text-slate-200 font-mono truncate">{anom.message}</p>
                    </div>

                    <div className="text-right shrink-0">
                      <span className="text-xs font-bold font-mono text-rose-400 block">
                        {(anom.anomaly_score * 100).toFixed(1)}%
                      </span>
                      <span className="text-[10px] text-slate-500">score</span>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Selected Event Investigation Detail (Right 5 Cols) */}
        <div className="lg:col-span-5 bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
          <div className="border-b border-slate-800 pb-3">
            <h4 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-rose-400" />
              <span>Event Investigation Inspector</span>
            </h4>
            <p className="text-xs text-slate-400 mt-0.5">Model attribution & statistical explanation</p>
          </div>

          {selectedEvent ? (
            <div className="space-y-4 text-xs">
              {/* Score Gauge */}
              <div className="bg-slate-950 border border-slate-800 rounded-lg p-3 space-y-1">
                <div className="flex justify-between font-medium">
                  <span className="text-slate-400">Suspiciousness Index:</span>
                  <span className="text-rose-400 font-bold font-mono text-sm">
                    {(selectedEvent.anomaly_score * 100).toFixed(1)}%
                  </span>
                </div>
                <div className="w-full bg-slate-800 h-2 rounded-full overflow-hidden">
                  <div
                    className="bg-gradient-to-r from-amber-500 to-rose-500 h-full"
                    style={{ width: `${selectedEvent.anomaly_score * 100}%` }}
                  />
                </div>
              </div>

              {/* Attribution Notes */}
              <div className="space-y-1">
                <span className="font-semibold text-slate-300">Model Explanation</span>
                <p className="text-slate-300 bg-slate-950 p-3 rounded-lg border border-slate-800 leading-relaxed font-sans">
                  {selectedEvent.explanation}
                </p>
              </div>

              {/* Message */}
              <div className="space-y-1">
                <span className="font-semibold text-slate-300">Log Message</span>
                <pre className="p-3 bg-slate-950 border border-slate-800 rounded-lg font-mono text-slate-200 text-[11px] whitespace-pre-wrap">
                  {selectedEvent.message}
                </pre>
              </div>

              {/* Normalized Wildcard Template */}
              <div className="space-y-1">
                <span className="font-semibold text-slate-300">Template Abstraction</span>
                <pre className="p-3 bg-slate-950 border border-slate-800 rounded-lg font-mono text-emerald-400 text-[11px] whitespace-pre-wrap">
                  {selectedEvent.template}
                </pre>
              </div>

              {/* Attributes */}
              <div className="grid grid-cols-2 gap-2 pt-2 border-t border-slate-800">
                <div><span className="text-slate-500">Service:</span> <span className="text-slate-200 font-mono">{selectedEvent.service}</span></div>
                <div><span className="text-slate-500">Severity:</span> <span className="text-slate-200 font-mono">{selectedEvent.level}</span></div>
                <div><span className="text-slate-500">Source:</span> <span className="text-slate-200 font-mono">{selectedEvent.source}</span></div>
                <div><span className="text-slate-500">Outlier Type:</span> <span className="text-slate-200 font-mono">{selectedEvent.outlier_type}</span></div>
              </div>

              {/* Action Button */}
              <div className="pt-2">
                <button
                  onClick={async () => {
                    try {
                      await api.createNote(activeDatasetId, {
                        title: `Anomaly Analysis: ${selectedEvent.service} #${selectedEvent.line_number}`,
                        notes: `Flagged as ${selectedEvent.outlier_type} with anomaly score ${(selectedEvent.anomaly_score * 100).toFixed(1)}%.\nMessage: ${selectedEvent.message}\nExplanation: ${selectedEvent.explanation}`,
                        review_status: 'INVESTIGATING',
                        log_record_id: selectedEvent.id
                      });
                      alert('Investigation note successfully created! View in Pattern Intelligence > Triage Notes.');
                    } catch (err: any) {
                      alert(`Failed to add note: ${err.message}`);
                    }
                  }}
                  className="w-full bg-slate-800 hover:bg-slate-700 text-blue-400 hover:text-blue-300 font-medium py-2 rounded-lg text-xs border border-slate-700 transition flex items-center justify-center gap-1.5"
                >
                  <ShieldAlert className="w-3.5 h-3.5" />
                  <span>Send to Pattern Intelligence Triage Notes</span>
                </button>
              </div>
            </div>
          ) : (
            <div className="py-20 text-center text-slate-500 text-xs">
              Select an anomalous event from the ranked list to inspect details.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
