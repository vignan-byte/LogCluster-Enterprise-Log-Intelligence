import React, { useState, useEffect } from 'react';
import { api } from '../services/api';
import { Dataset } from '../types';
import { Database, UploadCloud, Trash2, Sparkles, AlertCircle, CheckCircle, FileText, RefreshCw } from 'lucide-react';

interface DatasetManagementPageProps {
  onDatasetChange: () => void;
}

export const DatasetManagementPage: React.FC<DatasetManagementPageProps> = ({ onDatasetChange }) => {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [isUploading, setIsUploading] = useState<boolean>(false);
  const [isSeeding, setIsSeeding] = useState<boolean>(false);
  const [uploadError, setUploadError] = useState<string>('');
  const [uploadSuccess, setUploadSuccess] = useState<string>('');
  const [customName, setCustomName] = useState<string>('');
  const [dragActive, setDragActive] = useState<boolean>(false);
  const [maxUploadMb, setMaxUploadMb] = useState<number>(25);

  const loadDatasets = () => {
    api.getDatasets()
      .then((res) => setDatasets(res.items))
      .catch(console.error);
  };

  useEffect(() => {
    loadDatasets();
    api.getSettings()
      .then((s) => {
        if (s?.max_upload_size_mb) setMaxUploadMb(Number(s.max_upload_size_mb));
      })
      .catch(() => {});
  }, []);

  const handleFileUpload = async (file: File) => {
    setIsUploading(true);
    setUploadError('');
    setUploadSuccess('');

    try {
      const newDs = await api.uploadDataset(file, customName || undefined);
      setUploadSuccess(`Dataset "${newDs.name}" uploaded and parsed successfully (${newDs.parsed_count} logs ready)!`);
      setCustomName('');
      loadDatasets();
      onDatasetChange();
    } catch (err: any) {
      setUploadError(err.message || 'Upload failed');
    } finally {
      setIsUploading(false);
    }
  };

  const handleSeedSamples = async () => {
    setIsSeeding(true);
    try {
      await api.seedSampleDatasets();
      loadDatasets();
      onDatasetChange();
      setUploadSuccess('Sample datasets initialized successfully!');
    } catch (err: any) {
      setUploadError(err.message);
    } finally {
      setIsSeeding(false);
    }
  };

  const handleDeleteDataset = async (id: string, name: string) => {
    if (!window.confirm(`Are you sure you want to delete dataset "${name}"? This action cannot be undone.`)) {
      return;
    }
    try {
      await api.deleteDataset(id);
      loadDatasets();
      onDatasetChange();
    } catch (err: any) {
      alert(`Delete failed: ${err.message}`);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-100 tracking-tight flex items-center gap-2">
            <Database className="w-5 h-5 text-blue-400" />
            <span>Dataset Management</span>
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Ingest, parse, and maintain log collections. Supported formats: .log, .txt, .json, .jsonl, .csv.
          </p>
        </div>

        <button
          onClick={handleSeedSamples}
          disabled={isSeeding}
          className="flex items-center gap-2 bg-blue-600/20 text-blue-400 border border-blue-500/40 hover:bg-blue-600/30 text-xs font-semibold px-4 py-2 rounded-lg transition"
        >
          <Sparkles className="w-4 h-4" />
          <span>{isSeeding ? 'Generating Sample Logs...' : 'Seed Sample Datasets'}</span>
        </button>
      </div>

      {/* Upload Box */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-4">
        <h4 className="text-sm font-semibold text-slate-200">Upload New Log File</h4>

        <div className="flex flex-wrap items-center gap-3">
          <input
            type="text"
            placeholder="Custom Dataset Name (optional)..."
            value={customName}
            onChange={(e) => setCustomName(e.target.value)}
            className="flex-1 bg-slate-950 border border-slate-800 text-slate-200 text-xs rounded-lg px-3 py-2 focus:outline-none focus:ring-1 focus:ring-blue-500"
          />
        </div>

        <div
          onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragActive(false);
            if (e.dataTransfer.files && e.dataTransfer.files[0]) {
              handleFileUpload(e.dataTransfer.files[0]);
            }
          }}
          className={`border-2 border-dashed rounded-xl p-8 text-center transition cursor-pointer ${
            dragActive ? 'border-blue-500 bg-blue-950/20' : 'border-slate-800 bg-slate-950/40 hover:border-slate-700'
          }`}
          onClick={() => {
            const el = document.getElementById('file-upload-input');
            if (el) el.click();
          }}
        >
          <input
            id="file-upload-input"
            type="file"
            className="hidden"
            accept=".log,.txt,.json,.jsonl,.csv"
            onChange={(e) => {
              if (e.target.files && e.target.files[0]) {
                handleFileUpload(e.target.files[0]);
              }
            }}
          />
          <div className="flex flex-col items-center gap-2">
            <UploadCloud className="w-8 h-8 text-blue-400" />
            <p className="text-xs font-medium text-slate-300">
              Drag & drop your log file here, or <span className="text-blue-400 underline">browse files</span>
            </p>
            <p className="text-[11px] text-slate-500">
              Plain text logs, JSON Lines, Apache/Nginx combined access, CSV (Max size {maxUploadMb} MB)
            </p>
          </div>
        </div>

        {isUploading && (
          <div className="text-xs text-blue-400 flex items-center gap-2">
            <div className="w-4 h-4 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
            <span>Streaming file, parsing lines, and indexing records...</span>
          </div>
        )}

        {uploadError && (
          <div className="text-xs text-red-400 bg-red-950/40 border border-red-900/40 p-3 rounded-lg flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{uploadError}</span>
          </div>
        )}

        {uploadSuccess && (
          <div className="text-xs text-emerald-400 bg-emerald-950/40 border border-emerald-900/40 p-3 rounded-lg flex items-center gap-2">
            <CheckCircle className="w-4 h-4 shrink-0" />
            <span>{uploadSuccess}</span>
          </div>
        )}
      </div>

      {/* Datasets Table */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden shadow-sm">
        <div className="p-4 border-b border-slate-800 flex items-center justify-between">
          <h4 className="text-sm font-semibold text-slate-100">Imported Datasets ({datasets.length})</h4>
          <button
            onClick={loadDatasets}
            className="text-xs text-slate-400 hover:text-slate-200 flex items-center gap-1"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Refresh</span>
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="bg-slate-950 border-b border-slate-800 text-slate-400 uppercase font-semibold text-[10px] tracking-wider">
                <th className="py-3 px-3">Dataset Name</th>
                <th className="py-3 px-3">Original Filename</th>
                <th className="py-3 px-3">Detected Format</th>
                <th className="py-3 px-3 text-right">Total Lines</th>
                <th className="py-3 px-3 text-right">Parsed Records</th>
                <th className="py-3 px-3 text-right">Duplicates</th>
                <th className="py-3 px-3 text-center">Status</th>
                <th className="py-3 px-3 text-center">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 font-mono text-[11px]">
              {datasets.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-12 text-center text-slate-500 font-sans">
                    No datasets imported. Upload a file above or click "Seed Sample Datasets".
                  </td>
                </tr>
              ) : (
                datasets.map((d) => (
                  <tr key={d.id} className="hover:bg-slate-800/40 font-mono">
                    <td className="py-3 px-3 font-bold text-slate-200 font-sans">
                      {d.name}
                    </td>
                    <td className="py-3 px-3 text-slate-400 truncate max-w-[150px]">
                      {d.original_filename}
                    </td>
                    <td className="py-3 px-3">
                      <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300 uppercase text-[10px] font-sans font-semibold">
                        {d.format_type}
                      </span>
                    </td>
                    <td className="py-3 px-3 text-right text-slate-300">
                      {d.total_lines.toLocaleString()}
                    </td>
                    <td className="py-3 px-3 text-right text-emerald-400 font-semibold">
                      {d.parsed_count.toLocaleString()}
                    </td>
                    <td className="py-3 px-3 text-right text-slate-400">
                      {d.duplicate_count.toLocaleString()}
                    </td>
                    <td className="py-3 px-3 text-center font-sans">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                        d.status === 'READY' ? 'bg-emerald-950 text-emerald-300 border border-emerald-800' :
                        d.status === 'ERROR' ? 'bg-red-950 text-red-300 border border-red-800' : 'bg-amber-950 text-amber-300 border border-amber-800'
                      }`}>
                        {d.status}
                      </span>
                    </td>
                    <td className="py-3 px-3 text-center font-sans">
                      <button
                        onClick={() => handleDeleteDataset(d.id, d.name)}
                        className="text-slate-500 hover:text-red-400 p-1.5 rounded transition"
                        title="Delete dataset"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
