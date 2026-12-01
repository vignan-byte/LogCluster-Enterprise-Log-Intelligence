import React, { useState, useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { ErrorBoundary } from '../components/ErrorBoundary';
import { AuthModal } from '../components/AuthModal';
import { AuthStatusResponse, AuthUser, getStoredUser, setAuthToken } from '../services/api';
import { ChevronRight } from 'lucide-react';
import { Outlet } from 'react-router-dom';
import { Sidebar } from '../components/Sidebar';
import { Navbar } from '../components/Navbar';
import { api } from '../services/api';
import { Dataset } from '../types';

export const AppLayout: React.FC = () => {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>(() => {
    return localStorage.getItem('logcluster_selected_dataset') || '';
  });
  const [isSeeding, setIsSeeding] = useState<boolean>(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState<boolean>(false);

  const fetchDatasets = async () => {
    try {
      const res = await api.getDatasets();
      setDatasets(res.items);
      if (res.items.length > 0) {
        // If nothing selected or selected not in list, pick the first
        const found = res.items.find((d) => d.id === selectedDatasetId);
        if (!found) {
          const firstId = res.items[0].id;
          setSelectedDatasetId(firstId);
          localStorage.setItem('logcluster_selected_dataset', firstId);
        }
      }
    } catch (err) {
      console.error('Failed to fetch datasets', err);
    }
  };

  useEffect(() => {
    fetchDatasets();
  }, []);

  const handleSelectDataset = (id: string) => {
    setSelectedDatasetId(id);
    localStorage.setItem('logcluster_selected_dataset', id);
  };

  const location = useLocation();
  const [currentUser, setCurrentUser] = useState<AuthUser | null>(() => getStoredUser());
  const [authStatus, setAuthStatus] = useState<AuthStatusResponse | null>(null);
  const [authModalOpen, setAuthModalOpen] = useState<boolean>(false);
  const [authPromptNotice, setAuthPromptNotice] = useState<string | null>(null);

  const routeNames: Record<string, string> = {
    '/': 'Mission Control',
    '/mission-control': 'Mission Control',
    '/commerce': 'NEXUS Commerce Storefront',
    '/replay': 'Incident Replay Studio',
    '/overview': 'Dataset Analytics Overview',
    '/live-stream': 'Live Telemetry Stream',
    '/incidents': 'Incident Correlation Studio',
    '/baselines': 'Behavior Baselines',
    '/ml-lab': 'ML Execution Lab',
    '/clusters': 'Cluster Intelligence',
    '/anomalies': 'Anomaly Detection',
    '/advisor': 'Model Advisor',
    '/patterns': 'Pattern Intelligence',
    '/experiments': 'Model Comparison Matrix',
    '/visualizations': 'Visualization Studio',
    '/nexus': 'NEXUS Fault Simulator',
    '/incident-lab': 'Incident Benchmark Lab',
    '/research': 'Research Contributions',
    '/presentation': 'Presentation Mode',
    '/datasets': 'Dataset Management',
    '/logs': 'Log Explorer',
    '/reports': 'Reports & Exports',
    '/settings': 'Platform Settings',
  };

  useEffect(() => {
    api.authStatus().then((st) => {
      setAuthStatus(st);
      if (st.user) {
        setCurrentUser(st.user);
      } else if (!st.user && getStoredUser()) {
        setAuthToken(null, null);
        setCurrentUser(null);
      }
    }).catch(() => {});

    const onAuthChanged = (e: Event) => {
      const user = (e as CustomEvent)?.detail?.user ?? getStoredUser();
      setCurrentUser(user);
      fetchDatasets();
    };
    const onAuthRequired = (e: Event) => {
      const msg = (e as CustomEvent)?.detail?.message || 'Sign in or start an Academic Sandbox session to continue.';
      setAuthPromptNotice(msg);
      setAuthModalOpen(true);
    };
    window.addEventListener('logcluster-auth-changed', onAuthChanged);
    window.addEventListener('logcluster-auth-required', onAuthRequired);
    return () => {
      window.removeEventListener('logcluster-auth-changed', onAuthChanged);
      window.removeEventListener('logcluster-auth-required', onAuthRequired);
    };
  }, []);

  const handleSeedSamples = async () => {
    setIsSeeding(true);
    try {
      await api.seedSampleDatasets();
      await fetchDatasets();
    } catch (err: any) {
      console.error('Failed to seed datasets', err);
      if (String(err?.message || '').toLowerCase().includes('sign in') || String(err?.message || '').includes('Authentication')) {
        setAuthModalOpen(true);
      }
    } finally {
      setIsSeeding(false);
    }
  };

  const currentRouteLabel = routeNames[location.pathname] || 'Workspace';

  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-100 overflow-x-hidden">
      {/* Responsive Sidebar */}
      <Sidebar
        mobileOpen={mobileMenuOpen}
        onClose={() => setMobileMenuOpen(false)}
      />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <Navbar
          datasets={datasets}
          selectedDatasetId={selectedDatasetId}
          onSelectDataset={handleSelectDataset}
          onRefresh={fetchDatasets}
          onSeedSamples={handleSeedSamples}
          isSeeding={isSeeding}
          onToggleMobileMenu={() => setMobileMenuOpen((prev) => !prev)}
          currentUser={currentUser}
          authStatus={authStatus}
          onOpenAuthModal={() => setAuthModalOpen(true)}
        />

        {/* Route Breadcrumb Bar */}
        <div className="px-4 sm:px-6 lg:px-8 pt-3 flex items-center justify-between gap-2 text-xs text-slate-400">
          <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 min-w-0">
            <Link to="/" className="hover:text-slate-200 transition truncate">
              LogCluster
            </Link>
            <ChevronRight className="w-3.5 h-3.5 text-slate-600 shrink-0" />
            <span className="text-slate-200 font-medium truncate">{currentRouteLabel}</span>
          </nav>
          {authPromptNotice && !currentUser && (
            <button
              type="button"
              onClick={() => setAuthModalOpen(true)}
              className="text-[11px] text-amber-300 hover:text-amber-200 underline shrink-0"
            >
              Sign in required for edits
            </button>
          )}
        </div>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto overflow-y-auto overflow-x-hidden">
          <ErrorBoundary key={location.pathname}>
            {/* Provide activeDatasetId and refresh hook through outlet context */}
            <Outlet context={{ activeDatasetId: selectedDatasetId, onDatasetChange: fetchDatasets }} />
          </ErrorBoundary>
        </main>
      </div>

      <AuthModal
        isOpen={authModalOpen}
        onClose={() => {
          setAuthModalOpen(false);
          setAuthPromptNotice(null);
        }}
        currentUser={currentUser}
        authStatus={authStatus}
        onAuthChange={(user) => {
          setCurrentUser(user);
          setAuthPromptNotice(null);
          fetchDatasets();
        }}
      />
    </div>
  );
};
