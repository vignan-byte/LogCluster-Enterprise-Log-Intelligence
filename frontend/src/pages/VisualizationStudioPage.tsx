import React, { useState, useEffect } from 'react';
import { api } from '../services/api';
import { VisualizationResult, VisualizationPoint } from '../types';
import { ScatterPlot2D } from '../components/ScatterPlot2D';
import { ScatterChart, Play, Settings2, Info, Eye } from 'lucide-react';

interface VisualizationStudioPageProps {
  activeDatasetId: string;
}

export const VisualizationStudioPage: React.FC<VisualizationStudioPageProps> = ({ activeDatasetId }) => {
  const [vizData, setVizData] = useState<VisualizationResult | null>(null);
  const [selectedPoint, setSelectedPoint] = useState<VisualizationPoint | null>(null);
  const [isRunning, setIsRunning] = useState<boolean>(false);
  const [statusMsg, setStatusMsg] = useState<string>('');

  // Form config
  const [method, setMethod] = useState<string>('svd');
  const [perplexity, setPerplexity] = useState<number>(30);
  const [sampleLimit, setSampleLimit] = useState<number>(2000);

  const loadVisualization = () => {
    if (!activeDatasetId) return;
    api.getVisualization(activeDatasetId)
      .then((data) => {
        setVizData(data);
        if (data.points.length > 0) setSelectedPoint(data.points[0]);
      })
      .catch(console.error);
  };

  useEffect(() => {
    loadVisualization();
  }, [activeDatasetId]);

  const handleRunReduction = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeDatasetId) return;

    setIsRunning(true);
    setStatusMsg(`Computing 2D high-dimensional projection using ${method.toUpperCase()}...`);

    try {
      const res = await api.runVisualization(activeDatasetId, {
        method,
        perplexity,
        sample_limit: sampleLimit,
        random_state: 42,
      });
      setVizData(res);
      if (res.points.length > 0) setSelectedPoint(res.points[0]);
      setStatusMsg(`Projection completed in ${res.execution_time_ms} ms (${res.total_points} points plotted).`);
    } catch (err: any) {
      setStatusMsg(`Reduction failed: ${err.message}`);
    } finally {
      setIsRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h2 className="text-xl font-bold text-slate-100 tracking-tight flex items-center gap-2">
          <ScatterChart className="w-5 h-5 text-cyan-400" />
          <span>Visualization Studio</span>
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Explore high-dimensional vector representations in 2D space using TruncatedSVD (sparse PCA) and t-SNE manifold projections.
        </p>
      </div>

      {/* Projection Controls */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
        <form onSubmit={handleRunReduction} className="space-y-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-200 border-b border-slate-800 pb-3">
            <Settings2 className="w-4 h-4 text-cyan-400" />
            <span>Dimensionality Reduction Configuration</span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-4 gap-4 text-xs">
            {/* Method */}
            <div className="space-y-1">
              <label className="font-medium text-slate-300">Projection Method</label>
              <select
                value={method}
                onChange={(e) => setMethod(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-lg p-2 focus:outline-none"
              >
                <option value="svd">TruncatedSVD (Sparse PCA)</option>
                <option value="pca">Centered PCA</option>
                <option value="tsne">t-SNE (Non-linear Manifold)</option>
                <option value="umap">UMAP (Requires umap-learn)</option>
              </select>
            </div>

            {/* Perplexity (for t-SNE) */}
            {method === 'tsne' && (
              <div className="space-y-1">
                <label className="font-medium text-slate-300">Perplexity (5 - 50)</label>
                <input
                  type="number"
                  min="5"
                  max="50"
                  value={perplexity}
                  onChange={(e) => setPerplexity(Number(e.target.value))}
                  className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-lg p-2 focus:outline-none font-mono"
                />
              </div>
            )}

            {/* Sample limit */}
            <div className="space-y-1">
              <label className="font-medium text-slate-300">Sample Limit</label>
              <input
                type="number"
                min="100"
                max="5000"
                step="100"
                value={sampleLimit}
                onChange={(e) => setSampleLimit(Number(e.target.value))}
                className="w-full bg-slate-950 border border-slate-800 text-slate-200 rounded-lg p-2 focus:outline-none font-mono"
              />
            </div>

            {/* Submit */}
            <div className="flex items-end">
              <button
                type="submit"
                disabled={isRunning}
                className="w-full bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-white font-semibold py-2 px-4 rounded-lg flex items-center justify-center gap-2 transition shadow-sm"
              >
                <Play className="w-4 h-4 fill-current" />
                <span>{isRunning ? 'Projecting Space...' : 'Compute 2D Projection'}</span>
              </button>
            </div>
          </div>

          {statusMsg && (
            <p className="text-xs text-cyan-400 bg-cyan-950/40 border border-cyan-900/40 p-2.5 rounded-lg flex items-center gap-2">
              <Info className="w-3.5 h-3.5 shrink-0" />
              <span>{statusMsg}</span>
            </p>
          )}
        </form>
      </div>

      {/* Main Scatter Plot */}
      <ScatterPlot2D
        points={vizData?.points || []}
        method={vizData?.method || 'svd'}
        varianceExplained={vizData?.total_variance_explained}
        onSelectPoint={setSelectedPoint}
      />

      {/* Selected Point Inspection Drawer */}
      {selectedPoint && (
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
          <div className="flex items-center justify-between border-b border-slate-800 pb-3">
            <h4 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
              <Eye className="w-4 h-4 text-blue-400" />
              <span>Selected Point Inspection (Line #{selectedPoint.line_number})</span>
            </h4>
            <span className={`px-2 py-0.5 rounded text-xs font-bold ${
              selectedPoint.level === 'ERROR' || selectedPoint.level === 'CRITICAL' ? 'bg-red-950 text-red-300 border border-red-800' :
              selectedPoint.level === 'WARN' ? 'bg-amber-950 text-amber-300 border border-amber-800' : 'bg-blue-950 text-blue-300 border border-blue-800'
            }`}>
              {selectedPoint.level}
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-4 gap-4 text-xs">
            <div><span className="text-slate-500">Service:</span> <span className="text-slate-200 font-mono ml-1">{selectedPoint.service}</span></div>
            <div><span className="text-slate-500">Cluster ID:</span> <span className="text-slate-200 font-mono ml-1">{selectedPoint.cluster_id ?? 'None'}</span></div>
            <div><span className="text-slate-500">Is Anomaly:</span> <span className={`font-mono ml-1 font-semibold ${selectedPoint.is_anomaly ? 'text-rose-400' : 'text-slate-400'}`}>{selectedPoint.is_anomaly ? 'TRUE' : 'FALSE'}</span></div>
            <div><span className="text-slate-500">Coordinates:</span> <span className="text-slate-200 font-mono ml-1">({selectedPoint.x}, {selectedPoint.y})</span></div>
          </div>

          <div className="space-y-1">
            <span className="text-xs font-semibold text-slate-400">Log Preview:</span>
            <p className="p-3 bg-slate-950 border border-slate-800 rounded-lg text-slate-200 font-mono text-xs">
              {selectedPoint.message_preview}
            </p>
          </div>
        </div>
      )}
    </div>
  );
};
