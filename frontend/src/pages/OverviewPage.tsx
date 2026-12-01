import React, { useEffect, useState } from 'react';
import { api } from '../services/api';
import { Dataset, DatasetStats, LogRecord } from '../types';
import { MetricCard } from '../components/MetricCard';
import {
  FileText,
  Network,
  AlertTriangle,
  Clock,
  Activity,
  ArrowRight,
  TrendingUp,
  Cpu
} from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  AreaChart,
  Area,
  CartesianGrid
} from 'recharts';

interface OverviewPageProps {
  activeDatasetId: string;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({ activeDatasetId }) => {
  const [stats, setStats] = useState<DatasetStats | null>(null);
  const [recentAnomalies, setRecentAnomalies] = useState<LogRecord[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  useEffect(() => {
    if (!activeDatasetId) return;

    let isMounted = true;
    setIsLoading(true);

    Promise.all([
      api.getDatasetStats(activeDatasetId),
      api.getLogs(activeDatasetId, { is_anomaly: true, page: 1, page_size: 5, sort_by: 'anomaly_score', sort_desc: true })
    ])
      .then(([sData, lData]) => {
        if (isMounted) {
          setStats(sData);
          setRecentAnomalies(lData.items);
          setIsLoading(false);
        }
      })
      .catch((err) => {
        console.error('Failed to load overview data', err);
        if (isMounted) setIsLoading(false);
      });

    return () => {
      isMounted = false;
    };
  }, [activeDatasetId]);

  if (!activeDatasetId) {
    return (
      <div className="py-20 text-center space-y-3">
        <h3 className="text-lg font-semibold text-slate-300">No active dataset selected</h3>
        <p className="text-sm text-slate-500">Please choose or upload a log dataset from the navigation header.</p>
      </div>
    );
  }

  const levelData = stats?.level_counts
    ? Object.entries(stats.level_counts).map(([name, count]) => ({
        name,
        count,
      }))
    : [];

  const serviceData = stats?.service_counts
    ? Object.entries(stats.service_counts).map(([name, count]) => ({
        name: name.length > 12 ? name.substring(0, 12) + '...' : name,
        count,
      }))
    : [];

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="flex flex-wrap items-center justify-between gap-4 bg-gradient-to-r from-blue-950/40 via-slate-900 to-indigo-950/40 border border-blue-900/30 rounded-2xl p-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-100 tracking-tight">System Intelligence Overview</h1>
          <p className="text-sm text-slate-400 mt-1">
            Real-time telemetry, pattern clustering, and unsupervised anomaly detection on active dataset.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Link
            to="/clusters"
            className="flex items-center gap-2 bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold px-4 py-2 rounded-lg shadow-sm transition"
          >
            <span>Explore Clusters</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
          <Link
            to="/anomalies"
            className="flex items-center gap-2 bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold px-4 py-2 rounded-lg shadow-sm transition"
          >
            <span>Review Anomalies</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Total Events"
          value={stats?.total_logs.toLocaleString() || '0'}
          subtitle="Normalized & Parsed"
          icon={FileText}
          badge="100% Ingested"
          badgeColor="emerald"
        />
        <MetricCard
          title="Discovered Clusters"
          value={stats?.cluster_count || '0'}
          subtitle="Pattern Groups"
          icon={Network}
          badge={stats && stats.cluster_count > 0 ? 'Model Executed' : 'Pending Clustering'}
          badgeColor={stats && stats.cluster_count > 0 ? 'blue' : 'amber'}
        />
        <MetricCard
          title="Detected Anomalies"
          value={stats?.anomaly_count || '0'}
          subtitle={`Suspicious Rate: ${stats?.anomaly_percentage || 0}%`}
          icon={AlertTriangle}
          badge={stats && stats.anomaly_count > 0 ? 'Action Required' : 'Nominal'}
          badgeColor={stats && stats.anomaly_count > 0 ? 'rose' : 'slate'}
        />
        <MetricCard
          title="Active Services"
          value={stats ? Object.keys(stats.service_counts).length : 0}
          subtitle="Monitored Microservices"
          icon={Activity}
          badge="Healthy"
          badgeColor="emerald"
        />
      </div>

      {/* Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Severity Distribution */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
          <h4 className="text-sm font-semibold text-slate-200 flex items-center justify-between">
            <span>Log Severity Breakdown</span>
            <span className="text-xs text-slate-500 font-normal">By event frequency</span>
          </h4>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={levelData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                <XAxis dataKey="name" stroke="#64748b" fontSize={11} />
                <YAxis stroke="#64748b" fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '8px', fontSize: '12px' }}
                />
                <Bar dataKey="count" fill="#3b82f6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Top Monitored Services */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
          <h4 className="text-sm font-semibold text-slate-200 flex items-center justify-between">
            <span>Service Event Distribution</span>
            <span className="text-xs text-slate-500 font-normal">Top contributing services</span>
          </h4>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={serviceData} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" horizontal={false} />
                <XAxis type="number" stroke="#64748b" fontSize={11} />
                <YAxis dataKey="name" type="category" stroke="#64748b" fontSize={11} width={90} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '8px', fontSize: '12px' }}
                />
                <Bar dataKey="count" fill="#10b981" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Recent Suspicious Events Table */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h4 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-rose-400" />
              <span>Top Ranked Unusual Events</span>
            </h4>
            <p className="text-xs text-slate-400 mt-0.5">
              Identified by unsupervised Isolation Forest and Local Outlier Factor models.
            </p>
          </div>
          <Link
            to="/anomalies"
            className="text-xs text-blue-400 hover:text-blue-300 font-medium flex items-center gap-1"
          >
            <span>View All Anomalies</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        {recentAnomalies.length === 0 ? (
          <div className="py-8 text-center text-slate-500 text-xs">
            No anomalies identified yet. Execute an anomaly detection model from the Anomaly Center to rank events.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400 uppercase text-[10px] tracking-wider font-semibold">
                  <th className="py-2.5 px-3">#</th>
                  <th className="py-2.5 px-3">Severity</th>
                  <th className="py-2.5 px-3">Service</th>
                  <th className="py-2.5 px-3">Suspicious Score</th>
                  <th className="py-2.5 px-3">Outlier Type</th>
                  <th className="py-2.5 px-3">Log Message</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {recentAnomalies.map((anom) => (
                  <tr key={anom.id} className="hover:bg-slate-800/40">
                    <td className="py-2.5 px-3 font-mono text-slate-400">{anom.line_number}</td>
                    <td className="py-2.5 px-3">
                      <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-rose-950/80 text-rose-300 border border-rose-800/60">
                        {anom.level}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-slate-300 font-medium">{anom.service}</td>
                    <td className="py-2.5 px-3">
                      <span className="font-mono text-rose-400 font-bold">
                        {((anom.anomaly_score || 0) * 100).toFixed(1)}%
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-slate-400 font-mono text-[11px]">
                      {anom.outlier_type || 'statistical_novelty'}
                    </td>
                    <td className="py-2.5 px-3 text-slate-200 font-mono text-[11px] truncate max-w-lg">
                      {anom.message}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
