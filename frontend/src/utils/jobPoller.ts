/**
 * LogCluster V6.1.0 — Resilient Background Job Poller
 * Handles queued -> running transitions, phase updates, network interruptions,
 * terminal state termination, and unmount/dataset-switch cancellation.
 */
import { api } from '../services/api';

export interface BackgroundJobState {
  job_id: string;
  dataset_id?: string;
  task_type: string;
  execution_mode?: string;
  status: 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'FAILED' | 'CANCELLED' | string;
  progress: number; // 0.0 to 1.0
  phase?: string;
  message?: string;
  error?: string;
  result?: any;
  retry_count?: number;
  max_retries?: number;
}

export interface PollJobOptions {
  jobId: string;
  intervalMs?: number;
  maxConsecutiveErrors?: number;
  signal?: AbortSignal;
  onUpdate: (job: BackgroundJobState) => void;
}

export async function pollJobUntilTerminal({
  jobId,
  intervalMs = 800,
  maxConsecutiveErrors = 8,
  signal,
  onUpdate,
}: PollJobOptions): Promise<BackgroundJobState> {
  let consecutiveErrors = 0;

  while (true) {
    if (signal?.aborted) {
      throw new DOMException('Polling aborted due to context change', 'AbortError');
    }

    try {
      const job: BackgroundJobState = await api.getJobStatus(jobId);
      consecutiveErrors = 0;
      onUpdate(job);

      if (job.status === 'COMPLETED' || job.status === 'FAILED' || job.status === 'CANCELLED') {
        return job;
      }
    } catch (err: any) {
      consecutiveErrors += 1;
      if (consecutiveErrors >= maxConsecutiveErrors) {
        throw new Error(
          `Lost connection while tracking job ${jobId.slice(0, 8)}: ${err?.message || 'Network unavailable'}`
        );
      }
      // Exponential backoff on transient network drop while preserving polling
      await new Promise((resolve) => setTimeout(resolve, intervalMs * Math.min(4, consecutiveErrors)));
      continue;
    }

    await new Promise((resolve) => setTimeout(resolve, intervalMs));
  }
}
