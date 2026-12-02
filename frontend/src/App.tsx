import React from 'react';
import { BrowserRouter, Routes, Route, Navigate, useOutletContext } from 'react-router-dom';
import { AppLayout } from './layouts/AppLayout';

// V4 Pages
import { OverviewPage } from './pages/OverviewPage';
import { LogExplorerPage } from './pages/LogExplorerPage';
import { ClusterIntelligencePage } from './pages/ClusterIntelligencePage';
import { AnomalyDetectionPage } from './pages/AnomalyDetectionPage';
import { PatternIntelligencePage } from './pages/PatternIntelligencePage';
import { ModelComparisonPage } from './pages/ModelComparisonPage';
import { VisualizationStudioPage } from './pages/VisualizationStudioPage';
import { DatasetManagementPage } from './pages/DatasetManagementPage';
import { ReportsPage } from './pages/ReportsPage';
import { SettingsPage } from './pages/SettingsPage';

// V5 Enterprise Pages
import { MissionControlPage } from './pages/MissionControlPage';
import { LiveStreamPage } from './pages/LiveStreamPage';
import { IncidentIntelligencePage } from './pages/IncidentIntelligencePage';
import { BehaviorBaselinesPage } from './pages/BehaviorBaselinesPage';
import { MLExecutionLabPage } from './pages/MLExecutionLabPage';
import { ModelAdvisorPage } from './pages/ModelAdvisorPage';
import { NexusDemoPage } from './pages/NexusDemoPage';
import { IncidentLabPage } from './pages/IncidentLabPage';
import { ResearchContributionsPage } from './pages/ResearchContributionsPage';
import { PresentationModePage } from './pages/PresentationModePage';

// V6 Signature Pages
import { NexusCommercePage } from './pages/NexusCommercePage';
import { IncidentReplayPage } from './pages/IncidentReplayPage';

interface OutletContextType {
  activeDatasetId: string;
  onDatasetChange: () => void;
}

// Route wrappers providing outlet context
const MissionControlRoute = () => {
  const { activeDatasetId } = useOutletContext<OutletContextType>();
  return <MissionControlPage activeDatasetId={activeDatasetId} />;
};

const IncidentReplayRoute = () => {
  const { activeDatasetId } = useOutletContext<OutletContextType>();
  return <IncidentReplayPage activeDatasetId={activeDatasetId} />;
};

const LiveStreamRoute = () => {
  const { activeDatasetId } = useOutletContext<OutletContextType>();
  return <LiveStreamPage activeDatasetId={activeDatasetId} />;
};

const IncidentIntelligenceRoute = () => {
  const { activeDatasetId } = useOutletContext<OutletContextType>();
  return <IncidentIntelligencePage activeDatasetId={activeDatasetId} />;
};

const OverviewRoute = () => {
  const { activeDatasetId } = useOutletContext<OutletContextType>();
  return <OverviewPage activeDatasetId={activeDatasetId} />;
};

const LogExplorerRoute = () => {
  const { activeDatasetId } = useOutletContext<OutletContextType>();
  return <LogExplorerPage activeDatasetId={activeDatasetId} />;
};

const ClustersRoute = () => {
  const { activeDatasetId } = useOutletContext<OutletContextType>();
  return <ClusterIntelligencePage activeDatasetId={activeDatasetId} />;
};

const AnomaliesRoute = () => {
  const { activeDatasetId } = useOutletContext<OutletContextType>();
  return <AnomalyDetectionPage activeDatasetId={activeDatasetId} />;
};

const PatternsRoute = () => {
  const { activeDatasetId } = useOutletContext<OutletContextType>();
  return <PatternIntelligencePage activeDatasetId={activeDatasetId} />;
};

const ExperimentsRoute = () => {
  const { activeDatasetId } = useOutletContext<OutletContextType>();
  return <ModelComparisonPage activeDatasetId={activeDatasetId} />;
};

const VisualizationsRoute = () => {
  const { activeDatasetId } = useOutletContext<OutletContextType>();
  return <VisualizationStudioPage activeDatasetId={activeDatasetId} />;
};

const DatasetsRoute = () => {
  const { onDatasetChange } = useOutletContext<OutletContextType>();
  return <DatasetManagementPage onDatasetChange={onDatasetChange} />;
};

const ReportsRoute = () => {
  const { activeDatasetId } = useOutletContext<OutletContextType>();
  return <ReportsPage activeDatasetId={activeDatasetId} />;
};

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<AppLayout />}>
          {/* Intelligence & Operations */}
          <Route index element={<MissionControlRoute />} />
          <Route path="mission-control" element={<MissionControlRoute />} />
          <Route path="commerce" element={<NexusCommercePage />} />
          <Route path="nexus-commerce" element={<Navigate to="/commerce" replace />} />
          <Route path="replay" element={<IncidentReplayRoute />} />
          <Route path="overview" element={<OverviewRoute />} />
          <Route path="live-stream" element={<LiveStreamRoute />} />
          <Route path="incidents" element={<IncidentIntelligenceRoute />} />
          <Route path="baselines" element={<BehaviorBaselinesPage />} />

          {/* Machine Learning Core */}
          <Route path="ml-lab" element={<MLExecutionLabPage />} />
          <Route path="clusters" element={<ClustersRoute />} />
          <Route path="anomalies" element={<AnomaliesRoute />} />
          <Route path="advisor" element={<ModelAdvisorPage />} />
          <Route path="patterns" element={<PatternsRoute />} />
          <Route path="experiments" element={<ExperimentsRoute />} />
          <Route path="visualizations" element={<VisualizationsRoute />} />

          {/* Simulation & Research */}
          <Route path="nexus" element={<NexusDemoPage />} />
          <Route path="incident-lab" element={<IncidentLabPage />} />
          <Route path="research" element={<ResearchContributionsPage />} />
          <Route path="presentation" element={<PresentationModePage />} />

          {/* Data & Platform */}
          <Route path="datasets" element={<DatasetsRoute />} />
          <Route path="logs" element={<LogExplorerRoute />} />
          <Route path="reports" element={<ReportsRoute />} />
          <Route path="settings" element={<SettingsPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
