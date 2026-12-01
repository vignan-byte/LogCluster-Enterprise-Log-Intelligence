import React, { useState, useMemo, useRef } from 'react';
import { VisualizationPoint } from '../types';
import { Download } from 'lucide-react';

interface ScatterPlot2DProps {
  points: VisualizationPoint[];
  method: string;
  varianceExplained?: number;
  onSelectPoint?: (point: VisualizationPoint) => void;
}

const CLUSTER_COLORS = [
  '#3b82f6', // blue
  '#10b981', // emerald
  '#f59e0b', // amber
  '#8b5cf6', // purple
  '#ec4899', // pink
  '#06b6d4', // cyan
  '#84cc16', // lime
  '#f97316', // orange
  '#6366f1', // indigo
];

export const ScatterPlot2D: React.FC<ScatterPlot2DProps> = ({
  points,
  method,
  varianceExplained,
  onSelectPoint,
}) => {
  const [colorMode, setColorMode] = useState<'cluster' | 'anomaly' | 'level'>('cluster');
  const [hoveredPoint, setHoveredPoint] = useState<VisualizationPoint | null>(null);
  const svgRef = useRef<SVGSVGElement | null>(null);

  const handleExportSvg = () => {
    if (!svgRef.current) return;
    const serializer = new XMLSerializer();
    const source = serializer.serializeToString(svgRef.current);
    const blob = new Blob([source], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `logcluster_projection_${method}.svg`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleExportPng = () => {
    if (!svgRef.current) return;
    const serializer = new XMLSerializer();
    const source = serializer.serializeToString(svgRef.current);
    const svgBlob = new Blob([source], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(svgBlob);
    const img = new Image();
    img.onload = () => {
      const canvas = document.createElement('canvas');
      canvas.width = width * 2;
      canvas.height = height * 2;
      const ctx = canvas.getContext('2d');
      if (ctx) {
        ctx.fillStyle = '#020617';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
        const pngUrl = canvas.toDataURL('image/png');
        const a = document.createElement('a');
        a.href = pngUrl;
        a.download = `logcluster_projection_${method}.png`;
        a.click();
      }
      URL.revokeObjectURL(url);
    };
    img.src = url;
  };

  // Compute bounding box
  const bounds = useMemo(() => {
    if (!points || points.length === 0) return { minX: 0, maxX: 1, minY: 0, maxY: 1 };
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    points.forEach((p) => {
      if (p.x < minX) minX = p.x;
      if (p.x > maxX) maxX = p.x;
      if (p.y < minY) minY = p.y;
      if (p.y > maxY) maxY = p.y;
    });
    // Add 8% margin
    const padX = (maxX - minX) * 0.08 || 0.1;
    const padY = (maxY - minY) * 0.08 || 0.1;
    return {
      minX: minX - padX,
      maxX: maxX + padX,
      minY: minY - padY,
      maxY: maxY + padY,
    };
  }, [points]);

  const width = 800;
  const height = 480;

  const scaleX = (x: number) => {
    return ((x - bounds.minX) / (bounds.maxX - bounds.minX)) * (width - 60) + 30;
  };

  const scaleY = (y: number) => {
    return height - (((y - bounds.minY) / (bounds.maxY - bounds.minY)) * (height - 60) + 30);
  };

  const getPointColor = (p: VisualizationPoint) => {
    if (colorMode === 'anomaly') {
      return p.is_anomaly ? '#f43f5e' : '#475569';
    }
    if (colorMode === 'level') {
      if (p.level === 'CRITICAL' || p.level === 'ERROR') return '#ef4444';
      if (p.level === 'WARN') return '#f59e0b';
      if (p.level === 'DEBUG') return '#64748b';
      return '#3b82f6';
    }
    // Color mode: cluster
    if (p.cluster_id === undefined || p.cluster_id === null || p.cluster_id === -1) {
      return '#64748b'; // noise/unassigned
    }
    return CLUSTER_COLORS[p.cluster_id % CLUSTER_COLORS.length];
  };

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
      {/* Header controls */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h4 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
            <span>2D High-Dimensional Projection</span>
            <span className="text-xs font-normal text-slate-400">({method.toUpperCase()})</span>
          </h4>
          <p className="text-xs text-slate-400 mt-0.5">
            {varianceExplained
              ? `Total Variance Explained: ${(varianceExplained * 100).toFixed(1)}%`
              : 'Local distance structure preserved via cosine metric'}
          </p>
        </div>

        {/* Color mode selector + Export buttons */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-2 bg-slate-800 p-1 rounded-lg border border-slate-700 text-xs">
            <span className="text-slate-400 px-2 font-medium">Color by:</span>
            <button
              type="button"
              onClick={() => setColorMode('cluster')}
              className={`px-2.5 py-1 rounded font-medium transition ${
                colorMode === 'cluster' ? 'bg-blue-600 text-white shadow' : 'text-slate-300 hover:text-white'
              }`}
            >
              Cluster
            </button>
            <button
              type="button"
              onClick={() => setColorMode('anomaly')}
              className={`px-2.5 py-1 rounded font-medium transition ${
                colorMode === 'anomaly' ? 'bg-rose-600 text-white shadow' : 'text-slate-300 hover:text-white'
              }`}
            >
              Anomaly
            </button>
            <button
              type="button"
              onClick={() => setColorMode('level')}
              className={`px-2.5 py-1 rounded font-medium transition ${
                colorMode === 'level' ? 'bg-indigo-600 text-white shadow' : 'text-slate-300 hover:text-white'
              }`}
            >
              Severity
            </button>
          </div>
          {points.length > 0 && (
            <div className="flex items-center gap-1.5 text-xs">
              <button
                type="button"
                onClick={handleExportSvg}
                className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 font-medium"
              >
                <Download className="w-3.5 h-3.5 text-cyan-400" />
                <span>SVG</span>
              </button>
              <button
                type="button"
                onClick={handleExportPng}
                className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 font-medium"
              >
                <Download className="w-3.5 h-3.5 text-emerald-400" />
                <span>PNG</span>
              </button>
            </div>
          )}
        </div>
      </div>

      {/* SVG Canvas Area */}
      <div className="relative border border-slate-800 rounded-lg bg-slate-950/60 overflow-hidden flex items-center justify-center">
        {points.length === 0 ? (
          <div className="py-24 text-center text-slate-500 text-sm">
            No 2D points available. Execute dimensionality reduction to render plot.
          </div>
        ) : (
          <svg
            ref={svgRef}
            viewBox={`0 0 ${width} ${height}`}
            className="w-full h-auto max-h-[500px] select-none"
          >
            {/* Grid lines */}
            <line x1="30" y1={height / 2} x2={width - 30} y2={height / 2} stroke="#1e293b" strokeDasharray="3 3" />
            <line x1={width / 2} y1="30" x2={width / 2} y2={height - 30} stroke="#1e293b" strokeDasharray="3 3" />

            {/* Scatter points with frequency-aware sizing (Bug 10 Fix) */}
            {points.map((p) => {
              const cx = scaleX(p.x);
              const cy = scaleY(p.y);
              const color = getPointColor(p);
              const isHovered = hoveredPoint?.id === p.id;
              
              // Frequency-aware logarithmic point radius scaling
              const count = (p as any).occurrence_count || (p as any).count || 1;
              const baseRadius = Math.min(14, Math.max(3.5, Math.log2(count + 1) * 2.8));
              const radius = p.is_anomaly ? Math.max(5.5, baseRadius + 1) : isHovered ? baseRadius + 2.5 : baseRadius;

              return (
                <circle
                  key={p.id}
                  cx={cx}
                  cy={cy}
                  r={radius}
                  fill={color}
                  fillOpacity={p.is_anomaly ? 0.95 : isHovered ? 1.0 : 0.75}
                  stroke={isHovered || p.is_anomaly ? '#ffffff' : 'transparent'}
                  strokeWidth={isHovered ? 2 : p.is_anomaly ? 1.5 : 0}
                  className="cursor-pointer transition-transform hover:scale-125"
                  onMouseEnter={() => setHoveredPoint(p)}
                  onMouseLeave={() => setHoveredPoint(null)}
                  onClick={() => onSelectPoint && onSelectPoint(p)}
                />
              );
            })}
          </svg>
        )}

        {/* Floating Tooltip */}
        {hoveredPoint && (
          <div className="absolute bottom-4 left-4 bg-slate-900/95 border border-slate-700 backdrop-blur-md rounded-lg p-3 text-xs max-w-sm shadow-xl z-20 pointer-events-none">
            <div className="flex items-center justify-between gap-3 mb-1">
              <span className="font-semibold text-slate-200">Line #{hoveredPoint.line_number}</span>
              <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
                hoveredPoint.level === 'ERROR' || hoveredPoint.level === 'CRITICAL' ? 'bg-red-500/20 text-red-400' :
                hoveredPoint.level === 'WARN' ? 'bg-amber-500/20 text-amber-400' : 'bg-blue-500/20 text-blue-400'
              }`}>
                {hoveredPoint.level}
              </span>
            </div>
            <p className="text-slate-400 line-clamp-2 font-mono text-[11px]">{hoveredPoint.message_preview}</p>
            <div className="flex items-center gap-3 mt-2 pt-2 border-t border-slate-800 text-[10px] text-slate-400">
              <span>Cluster: {hoveredPoint.cluster_id !== undefined && hoveredPoint.cluster_id !== null ? hoveredPoint.cluster_id : 'None'}</span>
              <span>Count: {(hoveredPoint as any).occurrence_count || (hoveredPoint as any).count || 1} logs</span>
              {hoveredPoint.is_anomaly && (
                <span className="text-rose-400 font-semibold">Anomaly: {hoveredPoint.anomaly_score}</span>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
