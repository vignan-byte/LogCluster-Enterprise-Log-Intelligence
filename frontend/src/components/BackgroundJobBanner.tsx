import React from 'react';
import { Activity, AlertTriangle, Ban, CheckCircle, Clock, RotateCcw } from 'lucide-react';
import { BackgroundJobState } from '../utils/jobPoller';

interface BackgroundJobBannerProps {
  job: BackgroundJobState | null;
  statusMessage?: string;
  onCancel?: () => void;
  onRetry?: () => void;
}

export const BackgroundJobBanner: React.FC<BackgroundJobBannerProps> = ({
  job,
  statusMessage,
  onCancel,
  onRetry,
}) => {
  if (!job && !statusMessage) return null;

  const isRunning = job && (job.status === 'QUEUED' || job.status === 'RUNNING');
  const isFailed = job && job.status === 'FAILED';
  const isCancelled = job && job.status === 'CANCELLED';
  const isCompleted = job && job.status === 'COMPLETED';
  const pct = job ? Math.min(100, Math.max(0, Math.round((job.progress || 0) * 100))) : 0;

  return (
    <div
      className={`rounded-lg border p-3 text-xs space-y-2 ${
        isFailed
          ? 'bg-rose-950/40 border-rose-800/60 text-rose-200'
          : isCancelled
          ? 'bg-slate-900 border-slate-700 text-slate-300'
          : isCompleted
          ? 'bg-emerald-950/30 border-emerald-800/50 text-emerald-300'
          : 'bg-blue-950/40 border-blue-800/50 text-blue-200'
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          {job?.status === 'QUEUED' && <Clock className="w-3.5 h-3.5 text-blue-400 shrink-0" />}
          {job?.status === 'RUNNING' && <Activity className="w-3.5 h-3.5 text-amber-400 animate-spin shrink-0" />}
          {isCompleted && <CheckCircle className="w-3.5 h-3.5 text-emerald-400 shrink-0" />}
          {(isFailed || isCancelled) && <AlertTriangle className="w-3.5 h-3.5 text-rose-400 shrink-0" />}
          <span className="font-semibold">
            {job ? `${job.status}` : 'STATUS'}
          </span>
          {job && <span className="font-mono text-[11px] opacity-75">({job.job_id.slice(0, 8)})</span>}
          <span className="truncate">
            {job ? (job.error || job.phase || job.message || statusMessage) : statusMessage}
          </span>
        </div>

        <div className="flex items-center gap-2">
          {isRunning && <span className="font-mono font-bold text-amber-300">{pct}%</span>}
          {isRunning && onCancel && (
            <button
              type="button"
              onClick={onCancel}
              className="flex items-center gap-1 px-2 py-0.5 rounded bg-rose-950/70 border border-rose-700 text-rose-300 hover:bg-rose-900/70 transition"
            >
              <Ban className="w-3 h-3" />
              <span>Cancel</span>
            </button>
          )}
          {(isFailed || isCancelled) && onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="flex items-center gap-1 px-2 py-0.5 rounded bg-blue-600/30 border border-blue-500/50 text-blue-200 hover:bg-blue-600/50 transition"
            >
              <RotateCcw className="w-3 h-3" />
              <span>Retry Job</span>
            </button>
          )}
        </div>
      </div>

      {isRunning && (
        <div className="w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
          <div
            className="bg-amber-400 h-1.5 transition-all duration-300"
            style={{ width: `${pct}%` }}
          />
        </div>
      )}
    </div>
  );
};
