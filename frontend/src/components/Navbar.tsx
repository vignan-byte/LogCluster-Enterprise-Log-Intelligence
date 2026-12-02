import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, AuthStatusResponse, AuthUser } from '../services/api';
import { Dataset } from '../types';
import {
  Database,
  RefreshCw,
  Sun,
  Moon,
  Sparkles,
  Activity,
  X,
  CheckCircle2,
  XCircle,
  Clock,
  Ban,
  RotateCcw,
  Menu,
  Search,
  Bell,
  FileCode2,
  Shield,
  LogIn
} from 'lucide-react';

interface NavbarProps {
  datasets: Dataset[];
  selectedDatasetId: string;
  onSelectDataset: (id: string) => void;
  onRefresh: () => void;
  onSeedSamples: () => void;
  isSeeding?: boolean;
  onToggleMobileMenu?: () => void;
  currentUser?: AuthUser | null;
  authStatus?: AuthStatusResponse | null;
  onOpenAuthModal?: () => void;
}

export const Navbar: React.FC<NavbarProps> = ({
  datasets,
  selectedDatasetId,
  onSelectDataset,
  onRefresh,
  onSeedSamples,
  isSeeding = false,
  onToggleMobileMenu,
  currentUser,
  onOpenAuthModal,
}) => {
  const navigate = useNavigate();
  const [theme, setTheme] = useState<'dark' | 'light'>(() => {
    return document.documentElement.classList.contains('dark') ? 'dark' : 'light';
  });

  const [jobs, setJobs] = useState<any[]>([]);
  const [showJobsModal, setShowJobsModal] = useState<boolean>(false);
  const [systemInfo, setSystemInfo] = useState<any>(null);

  const [showSearchModal, setShowSearchModal] = useState<boolean>(false);
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [isSearching, setIsSearching] = useState<boolean>(false);

  const [showNotifs, setShowNotifs] = useState<boolean>(false);
  const [notifications, setNotifications] = useState<any[]>([]);

  const activeJobs = jobs.filter((j) => j.status === 'RUNNING' || j.status === 'QUEUED');

  const fetchJobs = async () => {
    try {
      const list = await api.listJobs();
      setJobs(list);
    } catch {
      // silent background polling
    }
  };

  const fetchNotifications = async () => {
    try {
      const data = await api.getNotifications();
      setNotifications(data.items || []);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    fetchJobs();
    fetchNotifications();
    api.getSystemInfo().then(setSystemInfo).catch(() => {});
    const interval = setInterval(() => {
      fetchJobs();
      fetchNotifications();
      api.getSystemInfo().then(setSystemInfo).catch(() => {});
    }, 5000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    const onThemeSync = (e: Event) => {
      const next = (e as CustomEvent)?.detail;
      if (next === 'dark' || next === 'light') {
        setTheme(next);
      }
    };
    window.addEventListener('logcluster-theme-changed', onThemeSync);
    return () => window.removeEventListener('logcluster-theme-changed', onThemeSync);
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setShowSearchModal(true);
      } else if (e.key === 'Escape') {
        setShowJobsModal(false);
        setShowSearchModal(false);
        setShowNotifs(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  const handleCancelJob = async (jobId: string) => {
    try {
      await api.cancelJob(jobId);
      fetchJobs();
    } catch (err) {
      console.error('Failed to cancel job', err);
    }
  };

  const handleRetryJob = async (jobId: string) => {
    try {
      await api.retryJob(jobId);
      fetchJobs();
    } catch (err) {
      console.error('Failed to retry job', err);
    }
  };

  const toggleTheme = () => {
    const nextTheme = theme === 'dark' ? 'light' : 'dark';
    setTheme(nextTheme);
    try {
      localStorage.setItem('logcluster_theme', nextTheme);
    } catch {
      // ignore storage failure
    }
    if (nextTheme === 'dark') {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
    window.dispatchEvent(new CustomEvent('logcluster-theme-changed', { detail: nextTheme }));
  };

  const handleSearch = async (q: string) => {
    setSearchQuery(q);
    if (!q.trim()) {
      setSearchResults([]);
      return;
    }
    setIsSearching(true);
    try {
      const res = await api.globalSearch(q.trim());
      setSearchResults(res.results || []);
    } catch {
      setSearchResults([]);
    } finally {
      setIsSearching(false);
    }
  };

  const workerStatus = systemInfo?.runtime?.worker_status || systemInfo?.worker_status || 'CHECKING';

  return (
    <>
      <header className="h-14 border-b border-slate-800 bg-slate-900/90 backdrop-blur-md px-3 sm:px-6 flex items-center justify-between gap-2 sticky top-0 z-20">
        {/* Left: Mobile Menu + Active Dataset Selector */}
        <div className="flex items-center gap-2 min-w-0 flex-1">
          {onToggleMobileMenu && (
            <button
              type="button"
              onClick={onToggleMobileMenu}
              aria-label="Open Navigation Menu"
              className="lg:hidden p-1.5 rounded-lg border border-slate-700 text-slate-300 hover:bg-slate-800 shrink-0"
            >
              <Menu className="w-4 h-4" />
            </button>
          )}
          <div className="hidden md:flex items-center gap-1.5 text-slate-400 text-xs font-medium shrink-0">
            <Database className="w-3.5 h-3.5 text-blue-400" />
            <span>Dataset:</span>
          </div>
          <select
            aria-label="Active Dataset Selector"
            value={selectedDatasetId}
            onChange={(e) => onSelectDataset(e.target.value)}
            className="bg-slate-800 border border-slate-700 text-slate-200 text-xs rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-blue-500 min-w-0 w-full max-w-[175px] sm:max-w-[260px] truncate"
          >
            {datasets.length === 0 ? (
              <option value="">No datasets loaded</option>
            ) : (
              datasets.map((ds) => (
                <option key={ds.id} value={ds.id}>
                  {ds.name} ({ds.parsed_count} logs)
                </option>
              ))
            )}
          </select>

          <button
            type="button"
            onClick={onRefresh}
            title="Refresh Datasets"
            aria-label="Refresh Datasets"
            className="p-1.5 rounded-lg border border-slate-700/80 text-slate-400 hover:text-slate-200 hover:bg-slate-800 transition shrink-0"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>

          {datasets.length === 0 && (
            <button
              type="button"
              onClick={onSeedSamples}
              disabled={isSeeding}
              className="hidden sm:flex items-center gap-1.5 bg-blue-600/20 hover:bg-blue-600/30 text-blue-300 border border-blue-500/30 text-xs font-medium px-2.5 py-1.5 rounded-lg transition shrink-0"
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>{isSeeding ? 'Seeding...' : 'Load Samples'}</span>
            </button>
          )}
        </div>

        {/* Right: Search, Notifications, Jobs Center, Docs, Theme & Identity */}
        <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
          {/* Global Search Trigger */}
          <button
            type="button"
            onClick={() => setShowSearchModal(true)}
            title="Global Search (Ctrl+K)"
            aria-label="Global Search"
            className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-slate-700 bg-slate-800/70 text-slate-300 hover:bg-slate-800 text-xs transition"
          >
            <Search className="w-3.5 h-3.5 text-slate-400" />
            <span className="hidden xl:inline">Search</span>
            <kbd className="hidden xl:inline text-[10px] px-1 py-0.2 bg-slate-900 border border-slate-700 rounded text-slate-400">
              Ctrl+K
            </kbd>
          </button>

          {/* Notifications Bell */}
          <div className="relative">
            <button
              type="button"
              onClick={() => {
                setShowNotifs((v) => !v);
                fetchNotifications();
              }}
              aria-label="Workspace Notifications"
              title="Notifications"
              className="relative p-1.5 rounded-lg border border-slate-700 text-slate-400 hover:text-slate-100 hover:bg-slate-800 transition"
            >
              <Bell className="w-4 h-4" />
              {notifications.length > 0 && (
                <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-rose-600 text-white text-[9px] font-bold flex items-center justify-center">
                  {Math.min(9, notifications.length)}
                </span>
              )}
            </button>

            {showNotifs && (
              <div
                role="dialog"
                aria-label="System Notifications"
                className="fixed sm:absolute right-3 sm:right-0 top-14 sm:top-10 w-[calc(100vw-24px)] sm:w-80 bg-slate-900 border border-slate-700 rounded-xl shadow-2xl z-40 overflow-hidden"
              >
                <div className="px-4 py-2.5 border-b border-slate-800 flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-200">Notifications ({notifications.length})</span>
                  <button
                    type="button"
                    onClick={() => setShowNotifs(false)}
                    className="text-slate-400 hover:text-slate-200"
                    aria-label="Close Notifications"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>
                <div className="max-h-72 overflow-y-auto divide-y divide-slate-800/70">
                  {notifications.length === 0 ? (
                    <div className="p-4 text-xs text-slate-400 text-center">No active alerts or failures.</div>
                  ) : (
                    notifications.map((n, idx) => (
                      <button
                        type="button"
                        key={n.id || idx}
                        onClick={() => {
                          setShowNotifs(false);
                          if (n.route) navigate(n.route);
                        }}
                        className="w-full text-left px-4 py-2.5 hover:bg-slate-800/60 transition block"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-medium text-slate-200 truncate">{n.title}</span>
                          <span className="text-[10px] font-mono uppercase px-1.5 py-0.5 rounded bg-slate-800 text-amber-300 shrink-0">
                            {n.severity || n.kind}
                          </span>
                        </div>
                        <p className="text-[11px] text-slate-400 mt-0.5 line-clamp-2">{n.message || n.detail}</p>
                      </button>
                    ))
                  )}
                </div>
              </div>
            )}
          </div>

          {/* API Docs */}
          <a
            href="/api/v1/docs"
            target="_blank"
            rel="noopener noreferrer"
            title="OpenAPI / Swagger Docs"
            aria-label="API Documentation"
            className="hidden sm:flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-700 text-slate-300 hover:text-white hover:bg-slate-800 text-xs transition"
          >
            <FileCode2 className="w-3.5 h-3.5 text-cyan-400" />
            <span className="hidden lg:inline">API Docs</span>
          </a>

          {/* Jobs Center Pill */}
          <button
            type="button"
            onClick={() => {
              fetchJobs();
              api.getSystemInfo().then(setSystemInfo).catch(() => {});
              setShowJobsModal(true);
            }}
            aria-label="Open Durable Background Jobs Center"
            className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border text-xs font-medium transition ${
              activeJobs.length > 0
                ? 'bg-amber-950/60 border-amber-500/40 text-amber-300'
                : 'bg-slate-800/80 border-slate-700 text-slate-300 hover:bg-slate-800'
            }`}
          >
            <Activity className={`w-3.5 h-3.5 ${activeJobs.length > 0 ? 'animate-pulse text-amber-400' : 'text-blue-400'}`} />
            <span className="hidden sm:inline">
              {activeJobs.length > 0 ? `${activeJobs.length} Running` : 'Jobs'}
            </span>
          </button>

          {/* Identity / Auth Button */}
          {onOpenAuthModal && (
            <button
              type="button"
              onClick={onOpenAuthModal}
              aria-label={currentUser ? `Workspace user ${currentUser.email}` : 'Sign In'}
              className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border text-xs font-medium transition ${
                currentUser
                  ? 'bg-emerald-950/50 border-emerald-500/40 text-emerald-300 hover:bg-emerald-950/80'
                  : 'bg-indigo-600/20 border-indigo-500/40 text-indigo-300 hover:bg-indigo-600/30'
              }`}
            >
              {currentUser ? <Shield className="w-3.5 h-3.5" /> : <LogIn className="w-3.5 h-3.5" />}
              <span className="hidden md:inline max-w-[110px] truncate">
                {currentUser ? currentUser.role : 'Sign In'}
              </span>
            </button>
          )}

          {/* Theme Toggle */}
          <button
            type="button"
            onClick={toggleTheme}
            title={theme === 'dark' ? 'Switch to Light Mode' : 'Switch to Dark Mode'}
            aria-label="Toggle Color Theme"
            className="p-1.5 rounded-lg border border-slate-700 text-slate-400 hover:text-slate-100 hover:bg-slate-800 transition shrink-0"
          >
            {theme === 'dark' ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-indigo-400" />}
          </button>
        </div>
      </header>

      {/* Global Search Modal */}
      {showSearchModal && (
        <div
          className="fixed inset-0 z-50 flex items-start justify-center pt-16 bg-black/60 backdrop-blur-sm p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Global Platform Search"
        >
          <div className="bg-slate-900 border border-slate-700 rounded-xl w-full max-w-xl shadow-2xl overflow-hidden">
            <div className="p-3 border-b border-slate-800 flex items-center gap-2">
              <Search className="w-4 h-4 text-slate-400 shrink-0" />
              <input
                type="text"
                autoFocus
                value={searchQuery}
                onChange={(e) => handleSearch(e.target.value)}
                placeholder="Search datasets, logs, incidents, or background jobs..."
                className="flex-1 bg-transparent text-sm text-slate-100 placeholder-slate-500 focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setShowSearchModal(false)}
                aria-label="Close Search Modal"
                className="p-1 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-slate-800"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="max-h-80 overflow-y-auto p-3 space-y-1.5">
              {isSearching ? (
                <div className="text-xs text-slate-400 py-6 text-center">Searching workspace...</div>
              ) : !searchQuery.trim() ? (
                <div className="text-xs text-slate-500 py-6 text-center">
                  Type to search across uploaded datasets, parsed logs, incident candidates, and background jobs.
                </div>
              ) : searchResults.length === 0 ? (
                <div className="text-xs text-slate-400 py-6 text-center">
                  No matches found for "{searchQuery}".
                </div>
              ) : (
                searchResults.map((item, idx) => (
                  <button
                    type="button"
                    key={`${item.kind}-${item.id}-${idx}`}
                    onClick={() => {
                      if (item.dataset_id) onSelectDataset(item.dataset_id);
                      setShowSearchModal(false);
                      navigate(item.route || '/');
                    }}
                    className="w-full text-left p-2.5 rounded-lg bg-slate-800/50 hover:bg-slate-800 border border-slate-800 flex items-start justify-between gap-2"
                  >
                    <div className="min-w-0">
                      <div className="text-xs font-semibold text-slate-200 truncate">{item.title}</div>
                      <div className="text-[11px] text-slate-400 truncate mt-0.5">{item.subtitle}</div>
                    </div>
                    <span className="text-[10px] font-mono uppercase px-1.5 py-0.5 rounded bg-slate-900 border border-slate-700 text-indigo-300 shrink-0">
                      {item.kind}
                    </span>
                  </button>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* Background Jobs Modal */}
      {showJobsModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Durable Background Jobs Center"
        >
          <div className="bg-slate-900 border border-slate-800 rounded-xl w-full max-w-2xl shadow-2xl overflow-hidden flex flex-col max-h-[80vh]">
            <div className="flex items-center justify-between px-6 py-4 border-b border-slate-800">
              <div className="flex items-center gap-2 min-w-0">
                <Activity className="w-5 h-5 text-blue-400 shrink-0" />
                <h3 className="font-semibold text-slate-100 truncate">Durable Background Jobs Center</h3>
              </div>
              <button
                type="button"
                onClick={() => setShowJobsModal(false)}
                aria-label="Close Jobs Center"
                className="p-1 rounded-lg hover:bg-slate-800 text-slate-400 hover:text-slate-200"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="px-6 py-3 bg-slate-950/60 border-b border-slate-800 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
              <div className="flex flex-wrap items-center gap-3">
                <span>
                  Worker:{' '}
                  <strong className={workerStatus === 'ONLINE' ? 'text-emerald-400' : 'text-amber-400'}>
                    {workerStatus}
                  </strong>
                </span>
                <span>Engine: <strong className="text-slate-200">V{systemInfo?.release_version || '6.2.0'}</strong></span>
                <span className="hidden sm:inline">Schema: <strong className="text-slate-300 font-mono">{systemInfo?.database_schema_revision || '0006_v62_security_and_isolation'}</strong></span>
              </div>
              <span className="text-slate-500">Auto-refreshes every 5s</span>
            </div>

            <div className="p-6 overflow-y-auto space-y-3 flex-1">
              {jobs.length === 0 ? (
                <div className="text-center py-8 text-slate-500 text-sm">
                  No background ML jobs submitted yet.
                </div>
              ) : (
                jobs.map((j) => (
                  <div
                    key={j.job_id}
                    className="p-3.5 rounded-lg bg-slate-800/60 border border-slate-700/70 flex flex-col gap-2"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2 min-w-0">
                        {j.status === 'COMPLETED' && <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />}
                        {j.status === 'FAILED' && <XCircle className="w-4 h-4 text-rose-400 shrink-0" />}
                        {(j.status === 'RUNNING' || j.status === 'QUEUED') && (
                          <Clock className="w-4 h-4 text-amber-400 animate-spin shrink-0" />
                        )}
                        {j.status === 'CANCELLED' && <Ban className="w-4 h-4 text-slate-400 shrink-0" />}
                        <span className="font-medium text-sm text-slate-200 truncate">{j.job_type}</span>
                        <span className="text-xs text-slate-500 font-mono">
                          ({j.job_id.slice(0, 8)})
                        </span>
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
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
                            type="button"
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
                            type="button"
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

                    {(j.status === 'RUNNING' || j.status === 'QUEUED') && (
                      <div className="w-full bg-slate-700/60 rounded-full h-1.5 overflow-hidden">
                        <div
                          className="bg-amber-400 h-1.5 transition-all duration-300"
                          style={{ width: `${Math.round((j.progress || 0) * 100)}%` }}
                        />
                      </div>
                    )}

                    {j.message && (
                      <p className="text-xs text-slate-400 break-words">{j.message}</p>
                    )}
                    {j.error && (
                      <p className="text-xs text-rose-400 bg-rose-950/40 p-2 rounded border border-rose-900 break-words">
                        {j.error}
                      </p>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
};
