import React, { useState, useEffect } from 'react';
import { api } from '../services/api';
import { LogRecord, PaginatedLogs, DatasetStats } from '../types';
import { LogTable } from '../components/LogTable';
import { Search, AlertTriangle, X, Download } from 'lucide-react';

interface LogExplorerPageProps {
  activeDatasetId: string;
}

export const LogExplorerPage: React.FC<LogExplorerPageProps> = ({ activeDatasetId }) => {
  const [logs, setLogs] = useState<LogRecord[]>([]);
  const [totalLogs, setTotalLogs] = useState<number>(0);
  const [stats, setStats] = useState<DatasetStats | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  // Filter states
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [useRegex, setUseRegex] = useState<boolean>(false);
  const [selectedLevel, setSelectedLevel] = useState<string>('');
  const [selectedService, setSelectedService] = useState<string>('');
  const [selectedCluster, setSelectedCluster] = useState<string>('');
  const [anomalyOnly, setAnomalyOnly] = useState<boolean>(false);
  const [startTime, setStartTime] = useState<string>('');
  const [endTime, setEndTime] = useState<string>('');
  const [sortBy, setSortBy] = useState<string>('line_number');
  const [sortDesc, setSortDesc] = useState<boolean>(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [isExporting, setIsExporting] = useState<boolean>(false);

  // Pagination states
  const [currentPage, setCurrentPage] = useState<number>(1);
  const [pageSize, setPageSize] = useState<number>(50);

  const fetchLogs = () => {
    if (!activeDatasetId) return;
    setIsLoading(true);
    setSearchError(null);

    const clusterVal = selectedCluster !== '' ? Number(selectedCluster) : undefined;
    const isAnomVal = anomalyOnly ? true : undefined;

    api.getLogs(activeDatasetId, {
      query: searchQuery || undefined,
      use_regex: useRegex,
      level: selectedLevel || undefined,
      service: selectedService || undefined,
      cluster_id: clusterVal,
      is_anomaly: isAnomVal,
      start_time: startTime || undefined,
      end_time: endTime || undefined,
      sort_by: sortBy,
      sort_desc: sortDesc,
      page: currentPage,
      page_size: pageSize,
    })
      .then((data: PaginatedLogs) => {
        setLogs(data.items);
        setTotalLogs(data.total);
        setIsLoading(false);
      })
      .catch((err) => {
        console.error('Error querying logs', err);
        setSearchError(err?.message || 'Error querying logs');
        setLogs([]);
        setTotalLogs(0);
        setIsLoading(false);
      });
  };

  useEffect(() => {
    if (activeDatasetId) {
      api.getDatasetStats(activeDatasetId).then(setStats).catch(console.error);
    }
  }, [activeDatasetId]);

  useEffect(() => {
    fetchLogs();
  }, [
    activeDatasetId,
    currentPage,
    pageSize,
    selectedLevel,
    selectedService,
    selectedCluster,
    anomalyOnly,
    startTime,
    endTime,
    sortBy,
    sortDesc
  ]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setCurrentPage(1);
    fetchLogs();
  };

  const handleExportLogs = async (format: 'csv' | 'json') => {
    if (!activeDatasetId || isExporting) return;
    setIsExporting(true);
    setSearchError(null);
    try {
      const clusterVal = selectedCluster !== '' ? Number(selectedCluster) : undefined;
      await api.exportLogs(
        activeDatasetId,
        {
          query: searchQuery || undefined,
          use_regex: useRegex,
          level: selectedLevel || undefined,
          service: selectedService || undefined,
          cluster_id: clusterVal,
          is_anomaly: anomalyOnly ? true : undefined,
          start_time: startTime || undefined,
          end_time: endTime || undefined,
        },
        format
      );
    } catch (err: any) {
      setSearchError(err?.message || 'Export failed');
    } finally {
      setIsExporting(false);
    }
  };

  const clearFilters = () => {
    setSearchQuery('');
    setUseRegex(false);
    setSelectedLevel('');
    setSelectedService('');
    setSelectedCluster('');
    setAnomalyOnly(false);
    setStartTime('');
    setEndTime('');
    setSearchError(null);
    setCurrentPage(1);
  };

  return (
    <div className="space-y-5">
      {/* Page Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-100 tracking-tight">Log Explorer</h1>
          <p className="text-xs text-slate-400 mt-1">
            Perform high-throughput multi-dimensional search, template inspection, time-range slicing, and anomaly filtering.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={!activeDatasetId || isExporting}
            onClick={() => handleExportLogs('csv')}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 hover:bg-slate-800 text-xs font-medium text-slate-200 disabled:opacity-50"
          >
            <Download className="w-3.5 h-3.5 text-emerald-400" />
            <span>Export CSV</span>
          </button>
          <button
            type="button"
            disabled={!activeDatasetId || isExporting}
            onClick={() => handleExportLogs('json')}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 hover:bg-slate-800 text-xs font-medium text-slate-200 disabled:opacity-50"
          >
            <Download className="w-3.5 h-3.5 text-blue-400" />
            <span>Export JSON</span>
          </button>
        </div>
      </div>

      {searchError && (
        <div className="p-3 rounded-lg bg-rose-950/50 border border-rose-800/70 text-xs text-rose-300">
          {searchError}
        </div>
      )}

      {/* Filter and Search Bar */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3">
        <form onSubmit={handleSearchSubmit} className="flex flex-wrap items-center gap-3">
          {/* Search Input */}
          <div className="relative flex-1 min-w-[260px]">
            <Search className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder={useRegex ? "Enter regex search (e.g. error.*failed)..." : "Search in message or normalized template..."}
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 text-slate-100 text-xs rounded-lg pl-9 pr-3 py-2 focus:outline-none focus:ring-1 focus:ring-blue-500 font-mono"
            />
          </div>

          {/* Regex Toggle */}
          <button
            type="button"
            onClick={() => setUseRegex(!useRegex)}
            className={`px-3 py-2 text-xs font-mono font-medium rounded-lg border transition ${
              useRegex
                ? 'bg-blue-600/20 text-blue-400 border-blue-500/40'
                : 'bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200'
            }`}
          >
            .* Regex
          </button>

          <button
            type="submit"
            className="bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold px-4 py-2 rounded-lg transition"
          >
            Search
          </button>
        </form>

        {/* Filter Dropdowns Row */}
        <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-slate-800/80 text-xs">
          {/* Level Filter */}
          <select
            value={selectedLevel}
            onChange={(e) => {
              setSelectedLevel(e.target.value);
              setCurrentPage(1);
            }}
            className="bg-slate-950 border border-slate-800 text-slate-300 rounded-lg px-2.5 py-1.5 focus:outline-none"
          >
            <option value="">All Severities</option>
            <option value="CRITICAL">CRITICAL</option>
            <option value="ERROR">ERROR</option>
            <option value="WARN">WARN</option>
            <option value="INFO">INFO</option>
            <option value="DEBUG">DEBUG</option>
          </select>

          {/* Service Filter */}
          <select
            value={selectedService}
            onChange={(e) => {
              setSelectedService(e.target.value);
              setCurrentPage(1);
            }}
            className="bg-slate-950 border border-slate-800 text-slate-300 rounded-lg px-2.5 py-1.5 focus:outline-none"
          >
            <option value="">All Services</option>
            {stats && Object.keys(stats.service_counts).map((svc) => (
              <option key={svc} value={svc}>{svc}</option>
            ))}
          </select>

          {/* Cluster Filter */}
          <select
            value={selectedCluster}
            onChange={(e) => {
              setSelectedCluster(e.target.value);
              setCurrentPage(1);
            }}
            className="bg-slate-950 border border-slate-800 text-slate-300 rounded-lg px-2.5 py-1.5 focus:outline-none"
          >
            <option value="">All Clusters</option>
            <option value="-1">Noise Points (-1)</option>
            {stats && Array.from({ length: stats.cluster_count }, (_, i) => (
              <option key={i} value={i}>Cluster {i}</option>
            ))}
          </select>

          {/* Anomaly Only Toggle */}
          <button
            type="button"
            onClick={() => {
              setAnomalyOnly(!anomalyOnly);
              setCurrentPage(1);
            }}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg border font-medium transition ${
              anomalyOnly
                ? 'bg-rose-600/20 text-rose-400 border-rose-500/40'
                : 'bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200'
            }`}
          >
            <AlertTriangle className="w-3.5 h-3.5 text-rose-400" />
            <span>Anomalies Only</span>
          </button>

          {/* Time Range Inputs */}
          <div className="flex flex-wrap items-center gap-1.5">
            <label className="text-slate-500" htmlFor="log-start-time">From:</label>
            <input
              id="log-start-time"
              type="text"
              placeholder="ISO start"
              value={startTime}
              onChange={(e) => {
                setStartTime(e.target.value);
                setCurrentPage(1);
              }}
              className="w-32 bg-slate-950 border border-slate-800 text-slate-300 rounded px-2 py-1 text-[11px] font-mono focus:outline-none focus:border-blue-500"
            />
            <label className="text-slate-500" htmlFor="log-end-time">To:</label>
            <input
              id="log-end-time"
              type="text"
              placeholder="ISO end"
              value={endTime}
              onChange={(e) => {
                setEndTime(e.target.value);
                setCurrentPage(1);
              }}
              className="w-32 bg-slate-950 border border-slate-800 text-slate-300 rounded px-2 py-1 text-[11px] font-mono focus:outline-none focus:border-blue-500"
            />
          </div>

          {/* Sort Control */}
          <div className="flex items-center gap-1.5 ml-auto">
            <span className="text-slate-500">Sort:</span>
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="bg-slate-950 border border-slate-800 text-slate-300 rounded px-2 py-1 focus:outline-none"
            >
              <option value="line_number">Line #</option>
              <option value="timestamp">Timestamp</option>
              <option value="anomaly_score">Anomaly Score</option>
            </select>
            <button
              onClick={() => setSortDesc(!sortDesc)}
              className="px-2 py-1 rounded bg-slate-950 border border-slate-800 text-slate-300 hover:bg-slate-800 font-mono"
            >
              {sortDesc ? 'DESC' : 'ASC'}
            </button>
          </div>

          {(searchQuery || selectedLevel || selectedService || selectedCluster || anomalyOnly) && (
            <button
              onClick={clearFilters}
              className="text-slate-400 hover:text-slate-200 flex items-center gap-1 ml-2 text-xs"
            >
              <X className="w-3.5 h-3.5" />
              <span>Clear</span>
            </button>
          )}
        </div>
      </div>

      {/* Main Log Table */}
      <LogTable
        logs={logs}
        isLoading={isLoading}
        totalLogs={totalLogs}
        currentPage={currentPage}
        pageSize={pageSize}
        onPageChange={setCurrentPage}
        onPageSizeChange={(newSize) => {
          setPageSize(newSize);
          setCurrentPage(1);
        }}
      />
    </div>
  );
};
