import React, { useState, useEffect, useRef } from 'react';
import {
  Radio,
  Pause,
  Play,
  Trash2,
  Filter,
  Search,
  ArrowDown,
  Clock,
  CheckCircle2,
  AlertTriangle,
  Info
} from 'lucide-react';
import { api } from '../services/api';

export interface LiveStreamPageProps {
  activeDatasetId?: string;
}

export const LiveStreamPage: React.FC<LiveStreamPageProps> = () => {
  const [events, setEvents] = useState<any[]>([]);
  const [isPaused, setIsPaused] = useState<boolean>(false);
  const [autoScroll, setAutoScroll] = useState<boolean>(true);
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [selectedService, setSelectedService] = useState<string>('ALL');
  const [selectedLevel, setSelectedLevel] = useState<string>('ALL');
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const logContainerRef = useRef<HTMLDivElement>(null);
  const eventSourceRef = useRef<EventSource | null>(null);

  useEffect(() => {
    // Connect to Server-Sent Events stream
    const sse = new EventSource('/api/v1/live/stream?history=40');
    eventSourceRef.current = sse;

    sse.onmessage = (msg) => {
      if (isPaused) return;
      try {
        const parsed = JSON.parse(msg.data);
        setEvents((prev) => {
          const next = [...prev, parsed];
          return next.slice(-500); // Keep last 500 in UI
        });
      } catch (err) {
        // SSE ping comment or parse notice
      }
    };

    sse.onerror = (err) => {
      console.warn('SSE connection notice', err);
    };

    return () => {
      sse.close();
    };
  }, [isPaused]);

  useEffect(() => {
    if (autoScroll && logContainerRef.current) {
      logContainerRef.current.scrollTop = logContainerRef.current.scrollHeight;
    }
  }, [events, autoScroll]);

  const handleClear = async () => {
    setEvents([]);
    try {
      await api.clearLiveBuffer();
    } catch (e) {
      console.error('Failed to clear buffer', e);
    }
  };

  const handleTogglePause = async () => {
    const nextState = !isPaused;
    setIsPaused(nextState);
    try {
      await api.pauseLive(nextState);
    } catch (e) {
      console.error('Failed to toggle pause', e);
    }
  };

  const filteredEvents = events.filter((ev) => {
    if (selectedService !== 'ALL' && ev.service !== selectedService) return false;
    if (selectedLevel !== 'ALL' && ev.level !== selectedLevel) return false;
    if (searchQuery) {
      const q = searchQuery.toLowerCase();
      const matchMsg = (ev.message || '').toLowerCase().includes(q);
      const matchSvc = (ev.service || '').toLowerCase().includes(q);
      if (!matchMsg && !matchSvc) return false;
    }
    return true;
  });

  return (
    <div className="space-y-4">
      {/* Top Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-slate-900 border border-slate-800 p-4 rounded-xl shadow-sm">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-emerald-500/20 text-emerald-400 flex items-center justify-center">
            <Radio className="w-5 h-5 animate-pulse" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-white tracking-tight">Live Event Stream</h1>
            <p className="text-xs text-slate-400">Server-Sent Events (SSE) real-time log observation buffer</p>
          </div>
        </div>

        {/* Action Controls */}
        <div className="flex items-center gap-2">
          <button
            onClick={handleTogglePause}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors ${
              isPaused
                ? 'bg-amber-500/20 text-amber-300 border-amber-500/30 hover:bg-amber-500/30'
                : 'bg-slate-800 text-slate-300 border-slate-700 hover:bg-slate-700'
            }`}
          >
            {isPaused ? <Play className="w-3.5 h-3.5" /> : <Pause className="w-3.5 h-3.5" />}
            {isPaused ? 'Resume Stream' : 'Pause Stream'}
          </button>

          <button
            onClick={() => setAutoScroll(!autoScroll)}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors ${
              autoScroll
                ? 'bg-blue-600/20 text-blue-400 border-blue-500/30'
                : 'bg-slate-800 text-slate-400 border-slate-700'
            }`}
          >
            <ArrowDown className="w-3.5 h-3.5" />
            Auto-Scroll
          </button>

          <button
            onClick={handleClear}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 transition-colors"
          >
            <Trash2 className="w-3.5 h-3.5" />
            Clear
          </button>
        </div>
      </div>

      {/* Filter Toolbar */}
      <div className="flex flex-wrap items-center gap-3 bg-slate-900 border border-slate-800 p-3 rounded-xl text-xs">
        <div className="flex-1 min-w-[200px] relative">
          <Search className="w-3.5 h-3.5 absolute left-3 top-2.5 text-slate-400" />
          <input
            type="text"
            placeholder="Search stream by message, service, or IP..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full bg-slate-800 text-slate-200 pl-8 pr-3 py-1.5 rounded-lg border border-slate-700 outline-none text-xs"
          />
        </div>

        <select
          value={selectedService}
          onChange={(e) => setSelectedService(e.target.value)}
          className="bg-slate-800 text-slate-200 px-3 py-1.5 rounded-lg border border-slate-700 outline-none text-xs"
        >
          <option value="ALL">All Services</option>
          <option value="auth-service">auth-service</option>
          <option value="order-service">order-service</option>
          <option value="payment-service">payment-service</option>
          <option value="db-service">db-service</option>
          <option value="api-gateway">api-gateway</option>
        </select>

        <select
          value={selectedLevel}
          onChange={(e) => setSelectedLevel(e.target.value)}
          className="bg-slate-800 text-slate-200 px-3 py-1.5 rounded-lg border border-slate-700 outline-none text-xs"
        >
          <option value="ALL">All Levels</option>
          <option value="INFO">INFO</option>
          <option value="WARN">WARN</option>
          <option value="ERROR">ERROR</option>
          <option value="CRITICAL">CRITICAL</option>
        </select>

        <span className="text-slate-400 ml-auto font-mono text-[11px]">
          Showing {filteredEvents.length} of {events.length} events
        </span>
      </div>

      {/* Stream Output Console */}
      <div
        ref={logContainerRef}
        className="bg-slate-950 border border-slate-800 rounded-xl p-3 h-[580px] overflow-y-auto font-mono text-xs space-y-1.5 shadow-inner"
      >
        {filteredEvents.length === 0 ? (
          <div className="h-full flex items-center justify-center text-slate-500 text-xs">
            Waiting for live stream events... (Start NEXUS traffic generator from Mission Control or NEXUS Demo)
          </div>
        ) : (
          filteredEvents.map((ev, idx) => {
            const isCrit = ev.level === 'CRITICAL';
            const isErr = ev.level === 'ERROR';
            const isWarn = ev.level === 'WARN';
            const isExpanded = expandedId === (ev.event_id || idx.toString());

            return (
              <div
                key={ev.event_id || idx}
                onClick={() => setExpandedId(isExpanded ? null : (ev.event_id || idx.toString()))}
                className={`p-2 rounded border cursor-pointer transition-colors ${
                  isCrit
                    ? 'bg-rose-950/30 border-rose-800/60 hover:bg-rose-950/50'
                    : isErr
                    ? 'bg-rose-900/20 border-rose-800/40 hover:bg-rose-900/30'
                    : isWarn
                    ? 'bg-amber-900/15 border-amber-800/40 hover:bg-amber-900/25'
                    : 'bg-slate-900/50 border-slate-800/60 hover:bg-slate-800/50'
                }`}
              >
                <div className="flex items-start gap-2">
                  <span className="text-slate-500 text-[10px] shrink-0 select-none">
                    {ev.timestamp ? ev.timestamp.substring(11, 23) : '--:--:--'}
                  </span>

                  <span
                    className={`text-[10px] font-bold px-1.5 py-0.2 rounded shrink-0 ${
                      isCrit || isErr
                        ? 'bg-rose-500/20 text-rose-400'
                        : isWarn
                        ? 'bg-amber-500/20 text-amber-400'
                        : 'bg-blue-500/20 text-blue-400'
                    }`}
                  >
                    {ev.level || 'INFO'}
                  </span>

                  <span className="text-purple-400 text-[11px] font-semibold shrink-0">
                    [{ev.service || 'unknown'}]
                  </span>

                  <span className="text-slate-200 flex-1 truncate">{ev.message}</span>

                  {ev.duration_ms !== undefined && (
                    <span
                      className={`text-[10px] shrink-0 font-medium ${
                        ev.duration_ms > 2000 ? 'text-rose-400' : 'text-slate-500'
                      }`}
                    >
                      {ev.duration_ms}ms
                    </span>
                  )}
                </div>

                {isExpanded && (
                  <div className="mt-2 pt-2 border-t border-slate-800 text-[11px] text-slate-400 space-y-1">
                    <pre className="bg-slate-900 p-2 rounded overflow-x-auto text-emerald-400">
                      {JSON.stringify(ev, null, 2)}
                    </pre>
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
