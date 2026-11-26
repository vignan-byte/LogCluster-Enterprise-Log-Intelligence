import React, { useState, useEffect, useRef } from 'react';
import {
  Play,
  Pause,
  RotateCcw,
  SkipForward,
  SkipBack,
  Clock,
  AlertTriangle,
  ShieldAlert,
  Activity,
  Layers,
  CheckCircle,
  Eye,
  Sliders,
  Zap,
  Server
} from 'lucide-react';
import { api } from '../services/api';

interface IncidentReplayPageProps {
  activeDatasetId?: string;
}

export const IncidentReplayPage: React.FC<IncidentReplayPageProps> = ({ activeDatasetId }) => {
  const [scenarios, setScenarios] = useState<any[]>([]);
  const [selectedScenario, setSelectedScenario] = useState<string>('DATABASE_CONNECTION_POOL_EXHAUSTION');
  const [speedFactor, setSpeedFactor] = useState<number>(1.0);
  const [replayData, setReplayData] = useState<any>(null);
  const [currentIndex, setCurrentIndex] = useState<number>(0);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [loading, setLoading] = useState<boolean>(true);

  const timerRef = useRef<any>(null);

  // Load scenarios on mount
  useEffect(() => {
    const loadScenarios = async () => {
      try {
        const scs = await api.getReplayScenarios();
        setScenarios(scs || []);
      } catch (err) {
        console.error('Failed to load replay scenarios', err);
      }
    };
    loadScenarios();
  }, []);

  // Prepare replay data when scenario or dataset changes
  const prepareReplay = async () => {
    setLoading(true);
    setIsPlaying(false);
    setCurrentIndex(0);
    try {
      const data = await api.prepareIncidentReplay({
        dataset_id: activeDatasetId && activeDatasetId !== '__LIVE_OPERATIONS__' ? activeDatasetId : undefined,
        scenario_id: selectedScenario,
        speed_factor: speedFactor,
        limit: 100
      });
      setReplayData(data);
    } catch (err) {
      console.error('Failed to prepare incident replay', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    prepareReplay();
  }, [selectedScenario, activeDatasetId]);

  // Handle Playback Interval
  useEffect(() => {
    if (isPlaying && replayData && replayData.timeline) {
      const stepMs = Math.max(50, Math.round(250 / speedFactor));
      timerRef.current = setInterval(() => {
        setCurrentIndex((prev) => {
          if (prev >= replayData.timeline.length - 1) {
            setIsPlaying(false);
            return prev;
          }
          return prev + 1;
        });
      }, stepMs);
    } else {
      if (timerRef.current) clearInterval(timerRef.current);
    }
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [isPlaying, replayData, speedFactor]);

  const handlePlayPause = () => {
    if (replayData && replayData.timeline && currentIndex >= replayData.timeline.length - 1) {
      setCurrentIndex(0);
    }
    setIsPlaying(!isPlaying);
  };

  const handleReset = () => {
    setIsPlaying(false);
    setCurrentIndex(0);
  };

  const handleStepForward = () => {
    if (replayData && currentIndex < replayData.timeline.length - 1) {
      setCurrentIndex(currentIndex + 1);
    }
  };

  const handleStepBack = () => {
    if (currentIndex > 0) {
      setCurrentIndex(currentIndex - 1);
    }
  };

  const currentEvent = replayData?.timeline?.[currentIndex] || null;

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-sm">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-indigo-600/20 text-indigo-400 flex items-center justify-center font-bold">
            <Clock className="w-6 h-6" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-xl font-bold text-white tracking-tight">Incident Replay Studio</h1>
              <span className="bg-indigo-500/10 text-indigo-400 border border-indigo-500/30 text-[10px] font-bold px-2 py-0.5 rounded tracking-wider uppercase">
                SIGNATURE INNOVATION
              </span>
            </div>
            <p className="text-xs text-slate-400">
              Deterministic incident playback, millisecond detection delay benchmarking, and unsupervised anomaly progression analysis.
            </p>
          </div>
        </div>

        {/* Prominent REPLAY MODE Banner */}
        <div className="flex items-center gap-2 bg-amber-950/60 border border-amber-600/50 px-3 py-1.5 rounded-lg text-amber-300 text-xs font-semibold">
          <span className="w-2.5 h-2.5 rounded-full bg-amber-400 animate-pulse" />
          <span>[REPLAY MODE — HISTORICAL TIMELINE]</span>
        </div>
      </div>

      {/* Control Toolbar */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          {/* Scenario Selector */}
          <div className="flex items-center gap-3">
            <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Scenario:</span>
            <select
              value={selectedScenario}
              onChange={(e) => setSelectedScenario(e.target.value)}
              className="bg-slate-800 text-xs text-slate-200 border border-slate-700 rounded-lg px-3 py-2 outline-none font-medium"
            >
              {scenarios.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.severity})
                </option>
              ))}
            </select>
          </div>

          {/* Speed Selector */}
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Speed:</span>
            {[0.5, 1.0, 2.0, 5.0].map((spd) => (
              <button
                key={spd}
                onClick={() => setSpeedFactor(spd)}
                className={`px-2.5 py-1 rounded text-xs font-bold transition ${
                  speedFactor === spd
                    ? 'bg-blue-600 text-white'
                    : 'bg-slate-800 text-slate-400 hover:text-slate-200'
                }`}
              >
                {spd}x
              </button>
            ))}
          </div>

          {/* Playback Transport Buttons */}
          <div className="flex items-center gap-2">
            <button
              onClick={handleReset}
              className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 transition"
              title="Reset Timeline"
            >
              <RotateCcw className="w-4 h-4" />
            </button>
            <button
              onClick={handleStepBack}
              disabled={currentIndex <= 0}
              className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 disabled:opacity-40 transition"
              title="Step Back"
            >
              <SkipBack className="w-4 h-4" />
            </button>
            <button
              onClick={handlePlayPause}
              className="flex items-center gap-1.5 px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-xs font-bold transition"
            >
              {isPlaying ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
              <span>{isPlaying ? 'Pause' : 'Play Timeline'}</span>
            </button>
            <button
              onClick={handleStepForward}
              disabled={!replayData || currentIndex >= replayData.timeline.length - 1}
              className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 disabled:opacity-40 transition"
              title="Step Forward"
            >
              <SkipForward className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Timeline Scrubber */}
        <div className="space-y-1 pt-2">
          <div className="flex justify-between text-xs text-slate-400">
            <span>Progress: Event {currentIndex + 1} of {replayData?.timeline?.length || 0}</span>
            <span className="font-mono text-slate-300">
              Offset: +{currentEvent?.offset_ms || 0}ms
            </span>
          </div>
          <input
            type="range"
            min={0}
            max={replayData?.timeline ? replayData.timeline.length - 1 : 0}
            value={currentIndex}
            onChange={(e) => {
              setCurrentIndex(Number(e.target.value));
              setIsPlaying(false);
            }}
            className="w-full accent-blue-500 cursor-pointer"
          />
        </div>
      </div>

      {/* Detection Delay Telemetry Gauge */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="flex items-center justify-between text-slate-400 mb-1">
            <span className="text-xs font-semibold uppercase tracking-wider">Detection Delay</span>
            <Clock className="w-4 h-4 text-amber-400" />
          </div>
          <div className="text-3xl font-extrabold text-amber-400">
            {replayData?.detection_delay_ms ?? 0} <span className="text-xs font-normal text-slate-400">ms</span>
          </div>
          <span className="text-[11px] text-slate-500">
            Lag from first abnormal log to first anomaly detection
          </span>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="flex items-center justify-between text-slate-400 mb-1">
            <span className="text-xs font-semibold uppercase tracking-wider">Timeline Stage</span>
            <Activity className="w-4 h-4 text-blue-400" />
          </div>
          <div className="text-lg font-bold text-white truncate">
            {currentEvent?.stage_marker?.replace(/_/g, ' ') || 'STEADY STATE'}
          </div>
          <span className="text-[11px] text-slate-500">Operational lifecycle phase</span>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="flex items-center justify-between text-slate-400 mb-1">
            <span className="text-xs font-semibold uppercase tracking-wider">Current Anomaly Score</span>
            <ShieldAlert className="w-4 h-4 text-rose-400" />
          </div>
          <div className="text-3xl font-extrabold text-white">
            {((currentEvent?.anomaly_score || 0) * 100).toFixed(0)}%
          </div>
          <span className="text-[11px] text-slate-500">
            {currentEvent?.is_anomaly ? 'Flagged as Outlier' : 'Within Normal Baseline'}
          </span>
        </div>
      </div>

      {/* Main Investigation Split: Current Log Inspection & Chronological Event Stream */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Selected Event Details (1 Col) */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
          <h2 className="text-sm font-semibold text-white tracking-wide uppercase flex items-center gap-2">
            <Eye className="w-4 h-4 text-blue-400" />
            Current Event Forensics
          </h2>

          {currentEvent ? (
            <div className="space-y-3 text-xs">
              <div className="p-3 bg-slate-800/60 rounded-lg border border-slate-700/60 space-y-1">
                <span className="text-[10px] uppercase font-semibold text-slate-400 block">Raw Event Message</span>
                <p className="font-mono text-slate-200 leading-relaxed text-[11px] break-words">
                  {currentEvent.message}
                </p>
              </div>

              <div className="grid grid-cols-2 gap-2 text-xs">
                <div className="p-2.5 bg-slate-800/40 rounded border border-slate-700/40">
                  <span className="text-[10px] text-slate-500 block">Service</span>
                  <span className="font-bold text-white font-mono">{currentEvent.service}</span>
                </div>
                <div className="p-2.5 bg-slate-800/40 rounded border border-slate-700/40">
                  <span className="text-[10px] text-slate-500 block">Severity</span>
                  <span className={`font-bold ${
                    currentEvent.level === 'CRITICAL' || currentEvent.level === 'ERROR'
                      ? 'text-rose-400'
                      : currentEvent.level === 'WARN'
                      ? 'text-amber-400'
                      : 'text-emerald-400'
                  }`}>
                    {currentEvent.level}
                  </span>
                </div>
              </div>

              <div className="p-3 bg-slate-800/40 rounded border border-slate-700/40 space-y-1">
                <span className="text-[10px] text-slate-500 block">Extracted Template</span>
                <span className="font-mono text-slate-300 text-[11px] block truncate">
                  {currentEvent.template}
                </span>
              </div>

              <div className="p-3 bg-slate-800/40 rounded border border-slate-700/40 space-y-1">
                <span className="text-[10px] text-slate-500 block">Assigned Cluster</span>
                <span className="font-semibold text-slate-200">
                  Cluster #{currentEvent.cluster_id ?? 'Unassigned'}
                </span>
              </div>
            </div>
          ) : (
            <p className="text-slate-500 italic py-6 text-center text-xs">No event selected</p>
          )}
        </div>

        {/* Timeline Log Stream (2 Cols) */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 lg:col-span-2 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white tracking-wide uppercase">Chronological Event Timeline</h2>
            <span className="text-xs text-slate-400">Click any row to jump scrubber</span>
          </div>

          <div className="max-h-96 overflow-y-auto space-y-1.5 pr-1">
            {replayData?.timeline?.map((ev: any, idx: number) => {
              const isSelected = idx === currentIndex;
              const isFirstAbnormal = ev.stage_marker === 'FIRST_ABNORMAL_EVENT';
              const isFirstDetected = ev.stage_marker === 'FIRST_ANOMALY_DETECTED';
              const isIncidentCreated = ev.stage_marker === 'INCIDENT_CANDIDATE_CREATED';

              return (
                <div
                  key={idx}
                  onClick={() => {
                    setCurrentIndex(idx);
                    setIsPlaying(false);
                  }}
                  className={`p-2.5 rounded-lg border text-xs cursor-pointer transition flex items-center justify-between gap-3 ${
                    isSelected
                      ? 'bg-blue-950/60 border-blue-500 shadow-md ring-1 ring-blue-500'
                      : isFirstDetected
                      ? 'bg-rose-950/40 border-rose-500/50'
                      : isFirstAbnormal
                      ? 'bg-amber-950/40 border-amber-500/50'
                      : isIncidentCreated
                      ? 'bg-purple-950/40 border-purple-500/50'
                      : 'bg-slate-800/40 border-slate-800 hover:bg-slate-800/80'
                  }`}
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="font-mono text-slate-500 text-[10px] w-8">#{idx + 1}</span>
                    <span className="font-mono text-slate-400 text-[10px]">+{ev.offset_ms}ms</span>
                    <span
                      className={`px-1.5 py-0.5 rounded text-[9px] font-bold ${
                        ev.level === 'CRITICAL' || ev.level === 'ERROR'
                          ? 'bg-rose-500/20 text-rose-400'
                          : ev.level === 'WARN'
                          ? 'bg-amber-500/20 text-amber-400'
                          : 'bg-slate-700 text-slate-300'
                      }`}
                    >
                      {ev.level}
                    </span>
                    <span className="font-mono text-purple-400 text-[11px]">[{ev.service}]</span>
                    <span className="text-slate-300 truncate max-w-xs">{ev.message}</span>
                  </div>

                  {/* Stage Marker Badge */}
                  {ev.stage_marker && ev.stage_marker !== 'BASELINE_STEADY_STATE' && (
                    <span
                      className={`px-2 py-0.5 rounded text-[9px] font-bold uppercase tracking-wider shrink-0 ${
                        isFirstDetected
                          ? 'bg-rose-600 text-white animate-pulse'
                          : isFirstAbnormal
                          ? 'bg-amber-600 text-white'
                          : isIncidentCreated
                          ? 'bg-purple-600 text-white'
                          : 'bg-slate-700 text-slate-300'
                      }`}
                    >
                      {ev.stage_marker.replace(/_/g, ' ')}
                    </span>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
};
