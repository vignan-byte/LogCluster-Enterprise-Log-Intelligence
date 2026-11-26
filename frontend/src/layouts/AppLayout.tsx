import React, { useState, useEffect } from 'react';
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

  const handleSeedSamples = async () => {
    setIsSeeding(true);
    try {
      await api.seedSampleDatasets();
      await fetchDatasets();
    } catch (err) {
      console.error('Failed to seed datasets', err);
    } finally {
      setIsSeeding(false);
    }
  };

  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-100">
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
        />

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto overflow-y-auto">
          {/* Provide activeDatasetId and refresh hook through outlet context */}
          <Outlet context={{ activeDatasetId: selectedDatasetId, onDatasetChange: fetchDatasets }} />
        </main>
      </div>
    </div>
  );
};
