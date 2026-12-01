import React, { useState, useEffect } from 'react';
import { Dataset } from '../types';
import { Database, Sun, Moon, Sparkles, RefreshCw, Activity, X, Ban, CheckCircle, AlertTriangle, Clock, Menu, RotateCcw } from 'lucide-react';
import { api } from '../services/api';

interface NavbarProps {
  datasets: Dataset[];
  selectedDatasetId: string;
  onSelectDataset: (id: string) => void;
  onRefresh: () => void;
  onSeedSamples: () => void;
  isSeeding?: boolean;
  onToggleMobileMenu?: () => void;
}

export const Navbar: React.FC<NavbarProps> = ({
  datasets,
  selectedDatasetId,
  onSelectDataset,
  onRefresh,
  onSeedSamples,
  isSeeding = false,
  onToggleMobileMenu,
}) => {
  const [theme, setTheme] = useState<'dark' | 'light'>(() => {
    return document.documentElement.classList.contains('dark') ? 'dark' : 'light';
  });

  const [jobs, setJobs] = useState<any[]>([]);
  const [showJobsModal, setShowJobsModal] = useState<boolean>(false);
  const [systemInfo, setSystemInfo] = useState<any>(null);

  const activeJobs = jobs.filter((j) => j.status === 'RUNNING' || j.status === 'QUEUED');

  const fetchJobs = async () => {
    try {
      const [jobList, sysInfo] = await Promise.all([
        api.listJobs().catch(() => []),
        api.getSystemInfo().catch(() => null)
      ]);
      setJobs(jobList || []);
      if (sysInfo) setSystemInfo(sysInfo);
    } catch {
      // Background poll failure non-blocking
    }
  };

  useEffect(() => {
    fetchJobs();
    const intervalMs = showJobsModal || activeJobs.length > 0 ? 2500 : 12000;
    const interval = setInterval(fetchJobs, intervalMs);
    return () => clearInterval(interval);
  }, [showJobsModal, activeJobs.length]);

  const handleRetryJob = async (jobId: string) => {
    try {
      await api.retryJob(jobId);
      await fetchJobs();
    } catch (e: any) {
      console.error('Failed to retry job', e);
    }
  };

  const toggleTheme = () => {
    const nextTheme = theme === 'dark' ? 'light' : 'dark';
    setTheme(nextTheme);
    if (nextTheme === 'dark') {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
  };

  const handleCancelJob = async (jobId: string) => {
    try {
      await api.cancelJob(jobId);
      await fetchJobs();
    } catch (e) {
      console.error('Failed to cancel job', e);
    }
  };

  return (
    <>
      <header className="h-16 border-b border-slate-800 bg-slate-900/80 backdrop-blur-md px-4 sm:px-6 flex items-center justify-between sticky top-0 z-30">
        {/* Dataset Selector & Mobile Toggle */}
        <div className="flex items-center gap-2 sm:gap-3">
          {onToggleMobileMenu && (
            <button
              onClick={onToggleMobileMenu}
              className="lg:hidden p-1.5 rounded-lg border border-slate-700 text-slate-400 hover:text-white hover:bg-slate-800 transition mr-1"
              aria-label="Toggle navigation drawer"
            >
              <Menu className="w-5 h-5" />
            </button>
          )}
          <div className="hidden sm:flex items-center gap-2 text-slate-400 text-xs font-semibold uppercase tracking-wider">
            <Database className="w-3.5 h-3.5 text-blue-400" />
            <span>Active Dataset:</span>
          </div>
          <select
            value={selectedDatasetId}
            onChange={(e) => onSelectDataset(e.target.value)}
            className="bg-slate-800 border border-slate-700 text-slate-100 text-sm rounded-lg px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-blue-500 font-medium"
          >
            <option value="__LIVE_OPERATIONS__">🔴 Live Operations (NEXUS & Stream)</option>
            {datasets.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name} ({d.total_lines} logs)
              </option>
            ))}
            {datasets.length === 0 && <option value="" disabled>No datasets uploaded</option>}
          </select>
          
          <button
            onClick={onRefresh}
            title="Refresh Data"
            className="p-1.5 rounded-lg border border-slate-700 text-slate-400 hover:text-slate-200 hover:bg-slate-800 transition"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        </div>

        {/* Actions & Status */}
        <div className="flex items-center gap-3">
          {/* Background Jobs Indicator */}
          <button
            onClick={() => setShowJobsModal(true)}
            className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
              activeJobs.length > 0
                ? 'bg-amber-950/40 border-amber-600/50 text-amber-300 hover:bg-amber-900/40'
                : 'bg-slate-800/80 border-slate-700 text-slate-400 hover:text-slate-200'
            }`}
          >
            <Activity className={`w-3.5 h-3.5 ${activeJobs.length > 0 ? 'animate-spin text-amber-400' : ''}`} />
            <span>
              {activeJobs.length > 0
                ? `${activeJobs[0].task_type}: ${Math.round(activeJobs[0].progress * 100)}%`
                : 'Jobs Center'}
            </span>
            {activeJobs.length > 0 && (
              <span className="w-2 h-2 rounded-full bg-amber-400 animate-ping ml-0.5" />
            )}
          </button>

          {/* Seed Sample Data button */}
          <button
            onClick={onSeedSamples}
            disabled={isSeeding}
            className="flex items-center gap-1.5 text-xs font-medium bg-blue-600/20 text-blue-400 border border-blue-500/30 hover:bg-blue-600/30 px-3 py-1.5 rounded-lg transition"
          >
            <Sparkles className="w-3.5 h-3.5" />
            <span>{isSeeding ? 'Seeding Samples...' : 'Load Sample Datasets'}</span>
          </button>

          {/* System Online Badge */}
          <div
            className={`flex items-center gap-2 px-2.5 py-1 rounded-full text-xs font-semibold border ${
              systemInfo?.status === 'HEALTHY'
                ? 'bg-emerald-950/60 border-emerald-800/60 text-emerald-400'
                : 'bg-amber-950/60 border-amber-800/60 text-amber-400'
            }`}
            title={`LogCluster V${systemInfo?.release_version || '6.1.0'} (${systemInfo?.status || 'UNKNOWN'}) — Worker: ${systemInfo?.runtime?.worker_status || 'UNKNOWN'}`}
          >
            <span
              className={`w-2 h-2 rounded-full ${
                systemInfo?.status === 'HEALTHY' ? 'bg-emerald-400 animate-pulse' : 'bg-amber-400'
              }`}
            />
            <span>
              LogCluster V{systemInfo?.release_version || '6.1.0'}
              {systemInfo?.status === 'DEGRADED' ? ' (DEGRADED)' : ''}
            </span>
          </div>

          {/* Theme Toggle */}
          <button
            onClick={toggleTheme}
            title="Toggle Theme"
            className="p-2 rounded-lg border border-slate-700 text-slate-400 hover:text-slate-100 hover:bg-slate-800 transition"
          >
            {theme === 'dark' ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-indigo-400" />}
          </button>
        </div>
      </header>

      {/* Background Jobs Modal */}
      {showJobsModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
          <div className="bg-slate-900 border border-slate-800 rounded-xl w-full max-w-2xl shadow-2xl overflow-hidden flex flex-col max-h-[80vh]">
            <div className="flex items-center justify-between px-6 py-4 border-b border-slate-800">
              <div className="flex items-center gap-2">
                <Activity className="w-5 h-5 text-blue-400" />
                <h3 className="font-semibold text-slate-100">Durable Background Jobs Center</h3>
              </div>
              <button
                onClick={() => setShowJobsModal(false)}
                className="p-1 rounded-lg hover:bg-slate-800 text-slate-400 hover:text-slate-200"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 overflow-y-auto space-y-3">
              {jobs.length === 0 ? (
                <p className="text-center text-slate-500 py-8 text-sm">No recent background jobs found.</p>
              ) : (
                jobs.map((j) => (
                  <div
                    key={j.job_id}
                    className="p-3.5 bg-slate-800/60 border border-slate-700/60 rounded-lg flex flex-col gap-2"
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        {j.status === 'COMPLETED' && <CheckCircle className="w-4 h-4 text-emerald-400" />}
                        {j.status === 'RUNNING' && <Activity className="w-4 h-4 text-amber-400 animate-spin" />}
                        {j.status === 'QUEUED' && <Clock className="w-4 h-4 text-blue-400" />}
                        {(j.status === 'FAILED' || j.status === 'CANCELLED') && <AlertTriangle className="w-4 h-4 text-rose-400" />}
                        <span className="font-semibold text-sm text-slate-200">{j.task_type}</span>
                        <span className="text-xs text-slate-500 font-mono">({j.job_id.slice(0, 8)})</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <span
                          className={`text-xs px-2 py-0.5 rounded-full font-medium ${
                            j.status === 'COMPLETED'
                              ? 'bg-emerald-950 text-emerald-400 border border-emerald-800'
                              : j.status === 'RUNNING'
                              ? 'bg-amber-950 text-amber-400 border border-amber-800'
                              : j.status === 'QUEUED'
                              ? 'bg-blue-950 text-blue-400 border border-blue-800'
                              : 'bg-rose-950 text-rose-400 border border-rose-800'
                          }`}
                        >
                          {j.status}
                        </span>
                        {(j.status === 'RUNNING' || j.status === 'QUEUED') && (
                          <button
                            onClick={() => handleCancelJob(j.job_id)}
                            title="Cancel Job"
                            className="flex items-center gap-1 text-xs bg-rose-950/60 text-rose-300 border border-rose-800 hover:bg-rose-900/60 px-2 py-0.5 rounded"
                          >
                            <Ban className="w-3 h-3" />
                            <span>Cancel</span>
                          </button>
                        )}
                        {(j.status === 'FAILED' || j.status === 'CANCELLED') && j.execution_mode !== 'LEGACY_INLINE' && (
                          <button
                            onClick={() => handleRetryJob(j.job_id)}
                            title="Retry Job"
                            className="flex items-center gap-1 text-xs bg-blue-950/60 text-blue-300 border border-blue-800 hover:bg-blue-900/60 px-2 py-0.5 rounded"
                          >
                            <RotateCcw className="w-3 h-3" />
                            <span>Retry</span>
                          </button>
                        )}
                      </div>
                    </div>

                    {/* Progress bar for running jobs */}
                    {(j.status === 'RUNNING' || j.status === 'QUEUED') && (
                      <div className="w-full bg-slate-700/60 rounded-full h-1.5 overflow-hidden">
                        <div
                          className="bg-amber-400 h-1.5 transition-all duration-300"
                          style={{ width: `${Math.round(j.progress * 100)}%` }}
                        />
                      </div>
                    )}

                    {j.message && (
                      <p className="text-xs text-slate-400 truncate">{j.message}</p>
                    )}
                  </div>
                ))
              )}
            </div>

            <div className="px-6 py-3 border-t border-slate-800 flex justify-between items-center text-xs text-slate-500">
              <span>Automatic local thread worker execution with crash recovery</span>
              <button
                onClick={fetchJobs}
                className="flex items-center gap-1 text-slate-400 hover:text-slate-200"
              >
                <RefreshCw className="w-3 h-3" />
                <span>Refresh</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
};
