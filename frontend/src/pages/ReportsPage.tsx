import React, { useState, useEffect } from 'react';
import { api } from '../services/api';
import { FileText, Download, FileSpreadsheet, FileCode, CheckCircle, ArrowDownToLine, Sparkles } from 'lucide-react';

interface ReportsPageProps {
  activeDatasetId: string;
}

export const ReportsPage: React.FC<ReportsPageProps> = ({ activeDatasetId }) => {
  const [reportData, setReportData] = useState<any>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [downloadingType, setDownloadingType] = useState<'pdf' | 'csv' | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  useEffect(() => {
    if (!activeDatasetId) return;
    setIsLoading(true);
    api.getJsonReport(activeDatasetId)
      .then((data) => {
        setReportData(data);
        setIsLoading(false);
      })
      .catch((err) => {
        console.error('Failed to load report data', err);
        setIsLoading(false);
      });
  }, [activeDatasetId]);

  const handleDownloadJson = () => {
    if (!reportData) return;
    const blob = new Blob([JSON.stringify(reportData, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `logcluster_report_${activeDatasetId}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-xl font-bold text-slate-100 tracking-tight flex items-center gap-2">
          <FileText className="w-5 h-5 text-emerald-400" />
          <span>Reports &amp; Exports</span>
        </h1>
        <p className="text-xs text-slate-400 mt-1">
          Generate comprehensive audit reports, academic evaluation summaries, and raw labeled data exports.
        </p>
      </div>

      {downloadError && (
        <div className="p-3 rounded-lg bg-rose-950/50 border border-rose-800 text-xs text-rose-300">
          {downloadError}
        </div>
      )}

      {/* Export Action Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* PDF Download */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3 hover:border-slate-700 transition">
          <div className="w-9 h-9 rounded-lg bg-red-600/20 text-red-400 border border-red-500/30 flex items-center justify-center">
            <FileText className="w-5 h-5" />
          </div>
          <div>
            <h4 className="text-sm font-semibold text-slate-100">Executive PDF Report</h4>
            <p className="text-xs text-slate-400 mt-1">
              Formatted multi-page document with statistical summary tables, ML evaluation metrics, and top anomalies.
            </p>
          </div>
          <button
            type="button"
            disabled={!activeDatasetId || downloadingType === 'pdf'}
            onClick={async () => {
              setDownloadError(null);
              setDownloadingType('pdf');
              try {
                await api.downloadReportPdf(activeDatasetId);
              } catch (err: any) {
                setDownloadError(err?.message || 'PDF download failed');
              } finally {
                setDownloadingType(null);
              }
            }}
            className="w-full bg-red-600 hover:bg-red-500 disabled:opacity-50 text-white text-xs font-semibold py-2 px-3 rounded-lg flex items-center justify-center gap-1.5 transition"
          >
            <Download className="w-3.5 h-3.5" />
            <span>{downloadingType === 'pdf' ? 'Downloading...' : 'Download PDF'}</span>
          </button>
        </div>

        {/* CSV Download */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3 hover:border-slate-700 transition">
          <div className="w-9 h-9 rounded-lg bg-emerald-600/20 text-emerald-400 border border-emerald-500/30 flex items-center justify-center">
            <FileSpreadsheet className="w-5 h-5" />
          </div>
          <div>
            <h4 className="text-sm font-semibold text-slate-100">Labeled CSV Export</h4>
            <p className="text-xs text-slate-400 mt-1">
              Full dataset export containing raw logs, extracted templates, cluster assignments, and anomaly scores.
            </p>
          </div>
          <button
            type="button"
            disabled={!activeDatasetId || downloadingType === 'csv'}
            onClick={async () => {
              setDownloadError(null);
              setDownloadingType('csv');
              try {
                await api.downloadReportCsv(activeDatasetId);
              } catch (err: any) {
                setDownloadError(err?.message || 'CSV export failed');
              } finally {
                setDownloadingType(null);
              }
            }}
            className="w-full bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-xs font-semibold py-2 px-3 rounded-lg flex items-center justify-center gap-1.5 transition"
          >
            <Download className="w-3.5 h-3.5" />
            <span>{downloadingType === 'csv' ? 'Exporting...' : 'Export CSV'}</span>
          </button>
        </div>

        {/* JSON Export */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3 hover:border-slate-700 transition">
          <div className="w-9 h-9 rounded-lg bg-blue-600/20 text-blue-400 border border-blue-500/30 flex items-center justify-center">
            <FileCode className="w-5 h-5" />
          </div>
          <div>
            <h4 className="text-sm font-semibold text-slate-100">Structured JSON Bundle</h4>
            <p className="text-xs text-slate-400 mt-1">
              Complete machine-readable JSON containing dataset metadata, cluster summaries, and metric payloads.
            </p>
          </div>
          <button
            onClick={handleDownloadJson}
            className="w-full bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold py-2 px-3 rounded-lg flex items-center justify-center gap-1.5 transition"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Export JSON</span>
          </button>
        </div>
      </div>

      {/* Report Preview Panel */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-4">
        <h4 className="text-sm font-semibold text-slate-100">Executive Report Preview</h4>

        {isLoading ? (
          <div className="py-12 text-center text-slate-500 text-xs">
            Compiling report statistics...
          </div>
        ) : !reportData ? (
          <div className="py-12 text-center text-slate-500 text-xs">
            No report available for this dataset.
          </div>
        ) : (
          <div className="space-y-4 text-xs">
            <div className="p-4 bg-slate-950 border border-slate-800 rounded-lg grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div>
                <span className="text-slate-500">Platform:</span>
                <p className="font-semibold text-slate-200 mt-0.5">{reportData.platform}</p>
              </div>
              <div>
                <span className="text-slate-500">Generated At:</span>
                <p className="font-semibold text-slate-200 mt-0.5">{new Date(reportData.report_generated_at).toLocaleString()}</p>
              </div>
              <div>
                <span className="text-slate-500">Total Lines:</span>
                <p className="font-semibold text-slate-200 mt-0.5">{reportData.dataset?.total_lines?.toLocaleString()}</p>
              </div>
              <div>
                <span className="text-slate-500">Format Detected:</span>
                <p className="font-semibold text-emerald-400 mt-0.5 uppercase">{reportData.dataset?.format}</p>
              </div>
            </div>

            {/* Ingestion & ML details */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="p-4 bg-slate-950 border border-slate-800 rounded-lg space-y-2">
                <span className="font-semibold text-slate-300">Clustering Status</span>
                {reportData.latest_clustering ? (
                  <div className="space-y-1 font-mono text-slate-300">
                    <p>Algorithm: {reportData.latest_clustering.algorithm}</p>
                    <p>Silhouette: {reportData.latest_clustering.metrics?.silhouette_score ?? 'N/A'}</p>
                    <p>Davies-Bouldin: {reportData.latest_clustering.metrics?.davies_bouldin_index ?? 'N/A'}</p>
                    <p>Execution Time: {reportData.latest_clustering.execution_time_ms} ms</p>
                  </div>
                ) : (
                  <p className="text-slate-500">No clustering experiment executed yet.</p>
                )}
              </div>

              <div className="p-4 bg-slate-950 border border-slate-800 rounded-lg space-y-2">
                <span className="font-semibold text-slate-300">Anomaly Detection Status</span>
                {reportData.latest_anomaly_detection ? (
                  <div className="space-y-1 font-mono text-slate-300">
                    <p>Algorithm: {reportData.latest_anomaly_detection.algorithm}</p>
                    <p>Anomalies Flagged: {reportData.latest_anomaly_detection.metrics?.anomalies_detected}</p>
                    <p>Anomaly Rate: {reportData.latest_anomaly_detection.metrics?.anomaly_percentage}%</p>
                    <p>Execution Time: {reportData.latest_anomaly_detection.execution_time_ms} ms</p>
                  </div>
                ) : (
                  <p className="text-slate-500">No anomaly detection experiment executed yet.</p>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
