import React, { useState } from 'react';
import { LogRecord } from '../types';
import { ChevronDown, ChevronRight, AlertTriangle, Copy, Check, Code } from 'lucide-react';

interface LogTableProps {
  logs: LogRecord[];
  isLoading?: boolean;
  totalLogs: number;
  currentPage: number;
  pageSize: number;
  onPageChange: (page: number) => void;
  onPageSizeChange: (size: number) => void;
}

export const LogTable: React.FC<LogTableProps> = ({
  logs,
  isLoading = false,
  totalLogs,
  currentPage,
  pageSize,
  onPageChange,
  onPageSizeChange,
}) => {
  const [expandedRow, setExpandedRow] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const totalPages = Math.ceil(totalLogs / pageSize) || 1;

  const copyText = (text: string, id: string) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 1500);
  };

  const getLevelBadge = (level: string) => {
    switch (level.toUpperCase()) {
      case 'CRITICAL':
      case 'FATAL':
        return 'bg-red-950/80 text-red-300 border-red-700/60';
      case 'ERROR':
        return 'bg-rose-950/60 text-rose-300 border-rose-800/60';
      case 'WARN':
      case 'WARNING':
        return 'bg-amber-950/60 text-amber-300 border-amber-800/60';
      case 'DEBUG':
        return 'bg-slate-800 text-slate-400 border-slate-700';
      default:
        return 'bg-blue-950/60 text-blue-300 border-blue-800/60';
    }
  };

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden shadow-sm">
      {/* Table Container */}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs border-collapse">
          <thead>
            <tr className="bg-slate-950/80 border-b border-slate-800 text-slate-400 uppercase font-semibold text-[11px] tracking-wider">
              <th className="py-3 px-3 w-10"></th>
              <th className="py-3 px-3 w-16">#</th>
              <th className="py-3 px-3 w-28">Timestamp</th>
              <th className="py-3 px-3 w-24">Severity</th>
              <th className="py-3 px-3 w-32">Service</th>
              <th className="py-3 px-3">Message Preview</th>
              <th className="py-3 px-3 w-24 text-center">Cluster</th>
              <th className="py-3 px-3 w-28 text-center">Anomaly</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60">
            {isLoading ? (
              <tr>
                <td colSpan={8} className="py-16 text-center text-slate-500 font-medium">
                  <div className="inline-block animate-spin w-5 h-5 border-2 border-blue-500 border-t-transparent rounded-full mr-2" />
                  Loading log records...
                </td>
              </tr>
            ) : logs.length === 0 ? (
              <tr>
                <td colSpan={8} className="py-16 text-center text-slate-500">
                  No matching records found (0 of 0).
                </td>
              </tr>
            ) : (
              logs.map((log) => {
                const isExpanded = expandedRow === log.id;
                return (
                  <React.Fragment key={log.id}>
                    <tr
                      onClick={() => setExpandedRow(isExpanded ? null : log.id)}
                      className={`hover:bg-slate-800/50 cursor-pointer transition ${
                        log.is_anomaly ? 'bg-rose-950/10' : ''
                      }`}
                    >
                      <td className="py-2.5 px-3 text-slate-500">
                        {isExpanded ? (
                          <ChevronDown className="w-4 h-4 text-blue-400" />
                        ) : (
                          <ChevronRight className="w-4 h-4" />
                        )}
                      </td>
                      <td className="py-2.5 px-3 font-mono text-slate-400">{log.line_number}</td>
                      <td className="py-2.5 px-3 text-slate-300 font-mono text-[11px] whitespace-nowrap">
                        {log.timestamp ? new Date(log.timestamp).toLocaleTimeString() : log.timestamp_str || '—'}
                      </td>
                      <td className="py-2.5 px-3">
                        <span className={`px-2 py-0.5 rounded text-[10px] font-bold border tracking-wider ${getLevelBadge(log.level)}`}>
                          {log.level}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 font-medium text-slate-300 truncate max-w-[120px]">
                        {log.service}
                      </td>
                      <td className="py-2.5 px-3 font-mono text-[11px] text-slate-200 truncate max-w-md">
                        {log.message}
                      </td>
                      <td className="py-2.5 px-3 text-center">
                        {log.cluster_id !== undefined && log.cluster_id !== null ? (
                          <span className={`px-2 py-0.5 rounded-full text-[10px] font-medium ${
                            log.cluster_id === -1 ? 'bg-slate-800 text-slate-400' : 'bg-blue-900/40 text-blue-300 border border-blue-700/40'
                          }`}>
                            {log.cluster_id === -1 ? 'Noise' : `C-${log.cluster_id}`}
                          </span>
                        ) : (
                          <span className="text-slate-600">—</span>
                        )}
                      </td>
                      <td className="py-2.5 px-3 text-center">
                        {log.is_anomaly ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-rose-900/40 text-rose-300 border border-rose-700/50 text-[10px] font-bold">
                            <AlertTriangle className="w-3 h-3 text-rose-400" />
                            {((log.anomaly_score || 0) * 100).toFixed(0)}%
                          </span>
                        ) : (
                          <span className="text-slate-600 font-mono text-[11px]">
                            {log.anomaly_score ? `${((log.anomaly_score) * 100).toFixed(0)}%` : '—'}
                          </span>
                        )}
                      </td>
                    </tr>

                    {/* Expanded Detail Panel */}
                    {isExpanded && (
                      <tr className="bg-slate-950/70 border-b border-slate-800">
                        <td colSpan={8} className="p-4 space-y-3">
                          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                            {/* Raw Message */}
                            <div className="space-y-1">
                              <div className="flex items-center justify-between text-xs text-slate-400">
                                <span className="font-semibold text-slate-300 flex items-center gap-1.5">
                                  <Code className="w-3.5 h-3.5 text-blue-400" /> Raw Log Message
                                </span>
                                <button
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    copyText(log.raw_text, log.id + '_raw');
                                  }}
                                  className="text-[11px] text-blue-400 hover:text-blue-300 flex items-center gap-1"
                                >
                                  {copiedId === log.id + '_raw' ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                                  {copiedId === log.id + '_raw' ? 'Copied' : 'Copy Raw'}
                                </button>
                              </div>
                              <pre className="p-3 bg-slate-900 border border-slate-800 rounded-lg text-slate-200 font-mono text-xs overflow-x-auto whitespace-pre-wrap">
                                {log.raw_text}
                              </pre>
                            </div>

                            {/* Extracted Normalized Template */}
                            <div className="space-y-1">
                              <div className="flex items-center justify-between text-xs text-slate-400">
                                <span className="font-semibold text-slate-300">Normalized Wildcard Template</span>
                                <span className="text-[10px] text-slate-500">Variables masked as &lt;*&gt;</span>
                              </div>
                              <pre className="p-3 bg-slate-900 border border-slate-800 rounded-lg text-emerald-300 font-mono text-xs overflow-x-auto whitespace-pre-wrap">
                                {log.template || 'Template extraction not performed.'}
                              </pre>
                            </div>
                          </div>

                          {/* Metadata row */}
                          <div className="flex flex-wrap items-center gap-6 text-xs text-slate-400 pt-1">
                            <div><span className="text-slate-500">Source:</span> <span className="text-slate-200 font-mono">{log.source}</span></div>
                            <div><span className="text-slate-500">Service:</span> <span className="text-slate-200 font-mono">{log.service}</span></div>
                            <div><span className="text-slate-500">Outlier Type:</span> <span className="text-slate-200 font-mono">{log.outlier_type || 'None'}</span></div>
                            <div><span className="text-slate-500">Anomaly Algorithm:</span> <span className="text-slate-200 font-mono">{log.anomaly_algorithm || 'None'}</span></div>
                          </div>
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination Footer */}
      <div className="p-3 bg-slate-950/80 border-t border-slate-800 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-400">
        <div className="flex items-center gap-2">
          <span>Rows per page:</span>
          <select
            value={pageSize}
            onChange={(e) => onPageSizeChange(Number(e.target.value))}
            className="bg-slate-800 border border-slate-700 text-slate-200 rounded px-2 py-1 focus:outline-none"
          >
            <option value={25}>25</option>
            <option value={50}>50</option>
            <option value={100}>100</option>
          </select>
          <span className="text-slate-500 ml-2">
            {totalLogs === 0
              ? 'Showing 0 of 0'
              : `Showing ${(currentPage - 1) * pageSize + 1} - ${Math.min(currentPage * pageSize, totalLogs)} of ${totalLogs}`}
          </span>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            onClick={() => onPageChange(currentPage - 1)}
            disabled={currentPage <= 1}
            className="px-2.5 py-1 rounded bg-slate-800 border border-slate-700 text-slate-300 hover:bg-slate-700 disabled:opacity-40 disabled:cursor-not-allowed"
          >
            Previous
          </button>
          <span className="px-2 text-slate-400">
            Page {currentPage} of {totalPages}
          </span>
          <button
            onClick={() => onPageChange(currentPage + 1)}
            disabled={currentPage >= totalPages}
            className="px-2.5 py-1 rounded bg-slate-800 border border-slate-700 text-slate-300 hover:bg-slate-700 disabled:opacity-40 disabled:cursor-not-allowed"
          >
            Next
          </button>
        </div>
      </div>
    </div>
  );
};
