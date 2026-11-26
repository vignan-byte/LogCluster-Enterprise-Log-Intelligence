import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Search,
  Network,
  AlertTriangle,
  Layers,
  GitCompare,
  ScatterChart,
  Database,
  FileText,
  Settings,
  ShieldCheck,
  X,
  Radio,
  Cpu,
  Compass,
  Server,
  FlaskConical,
  GraduationCap,
  Presentation,
  TrendingUp,
  ShieldAlert,
  Package,
  Clock
} from 'lucide-react';

interface SidebarProps {
  mobileOpen?: boolean;
  onClose?: () => void;
}

interface NavSection {
  title: string;
  items: {
    to: string;
    label: string;
    icon: any;
    badge?: string;
  }[];
}

export const Sidebar: React.FC<SidebarProps> = ({ mobileOpen = false, onClose }) => {
  const sections: NavSection[] = [
    {
      title: 'INTELLIGENCE & OPERATIONS',
      items: [
        { to: '/', label: 'Mission Control', icon: LayoutDashboard },
        { to: '/commerce', label: 'NEXUS Commerce', icon: Package, badge: 'REAL' },
        { to: '/replay', label: 'Incident Replay', icon: Clock, badge: 'STUDIO' },
        { to: '/live-stream', label: 'Live Event Stream', icon: Radio, badge: 'SSE' },
        { to: '/incidents', label: 'Incident Intelligence', icon: AlertTriangle },
        { to: '/baselines', label: 'Behavior Baselines', icon: TrendingUp },
      ]
    },
    {
      title: 'MACHINE LEARNING CORE',
      items: [
        { to: '/ml-lab', label: 'ML Execution Lab', icon: Cpu },
        { to: '/clusters', label: 'Cluster Intelligence', icon: Network },
        { to: '/anomalies', label: 'Anomaly Center', icon: ShieldAlert },
        { to: '/advisor', label: 'Model Advisor', icon: Compass },
        { to: '/patterns', label: 'Pattern Intelligence', icon: Layers },
        { to: '/experiments', label: 'Model Comparison', icon: GitCompare },
        { to: '/visualizations', label: 'Visualization Studio', icon: ScatterChart },
      ]
    },
    {
      title: 'RESEARCH & LABS',
      items: [
        { to: '/nexus', label: 'NEXUS Simulator', icon: Server, badge: '5-SVC' },
        { to: '/incident-lab', label: 'Incident Lab', icon: FlaskConical },
        { to: '/research', label: 'Research & Defense', icon: GraduationCap },
        { to: '/presentation', label: 'Defense Presentation', icon: Presentation },
      ]
    },
    {
      title: 'DATA & PLATFORM',
      items: [
        { to: '/datasets', label: 'Dataset Management', icon: Database },
        { to: '/logs', label: 'Log Explorer', icon: Search },
        { to: '/reports', label: 'Reports & Exports', icon: FileText },
        { to: '/settings', label: 'Settings', icon: Settings },
      ]
    }
  ];

  return (
    <>
      {/* Mobile Backdrop Overlay */}
      {mobileOpen && (
        <div
          className="fixed inset-0 bg-black/60 backdrop-blur-sm z-40 lg:hidden transition-opacity"
          onClick={onClose}
        />
      )}

      {/* Sidebar Panel */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 w-64 bg-slate-900 border-r border-slate-800 flex flex-col shrink-0 h-screen transition-transform duration-200 ease-in-out lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0 shadow-2xl' : '-translate-x-full'
        }`}
      >
        {/* Brand Header */}
        <div className="h-16 px-5 flex items-center justify-between border-b border-slate-800 shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-tr from-blue-600 via-indigo-600 to-cyan-500 flex items-center justify-center text-white shadow-md shadow-blue-500/20">
              <Network className="w-5 h-5" />
            </div>
            <div>
              <span className="font-bold text-sm tracking-tight text-white block">LogCluster V6.0</span>
              <span className="text-[10px] text-cyan-400 font-semibold tracking-wide uppercase block">Enterprise SRE</span>
            </div>
          </div>

          {/* Close button for mobile */}
          {onClose && (
            <button
              onClick={onClose}
              className="lg:hidden p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
              aria-label="Close menu"
            >
              <X className="w-5 h-5" />
            </button>
          )}
        </div>

        {/* Navigation Sections */}
        <nav className="flex-1 py-3 px-3 space-y-4 overflow-y-auto scrollbar-thin scrollbar-thumb-gray-800">
          {sections.map((section) => (
            <div key={section.title} className="space-y-1">
              <div className="px-3 text-[10px] font-bold text-slate-500 uppercase tracking-wider font-mono">
                {section.title}
              </div>
              <div className="space-y-0.5">
                {section.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === '/'}
                      onClick={() => {
                        if (onClose) onClose();
                      }}
                      className={({ isActive }) =>
                        `flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition-colors ${
                          isActive
                            ? 'bg-blue-600/20 text-blue-400 border border-blue-500/40 shadow-sm'
                            : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/60'
                        }`
                      }
                    >
                      <div className="flex items-center gap-2.5 truncate">
                        <Icon className="w-4 h-4 shrink-0 text-slate-400 group-hover:text-white" />
                        <span className="truncate">{item.label}</span>
                      </div>
                      {item.badge && (
                        <span className="text-[9px] font-mono px-1.5 py-0.2 bg-blue-500/20 border border-blue-500/30 text-blue-300 rounded">
                          {item.badge}
                        </span>
                      )}
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        {/* Academic Coursework Badge Footer */}
        <div className="p-3.5 border-t border-slate-800 text-xs text-slate-500 space-y-1 bg-slate-950/60 shrink-0">
          <div className="flex items-center gap-1.5 text-slate-300 font-semibold text-[11px]">
            <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
            <span>INT396 Unsupervised ML</span>
          </div>
          <p className="text-[10px] text-slate-500">Autonomous Enterprise Platform • V6.0 Final</p>
        </div>
      </aside>
    </>
  );
};
