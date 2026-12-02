import React, { useState } from 'react';
import {
  Presentation,
  ChevronLeft,
  ChevronRight,
  Maximize2,
  Play,
  Layers,
  Activity,
  Cpu,
  ShieldCheck,
  CheckCircle2,
  ExternalLink,
  Flame,
  Zap,
  Server
} from 'lucide-react';

interface Slide {
  id: number;
  category: string;
  title: string;
  subtitle: string;
  points: string[];
  demoTarget?: string;
  demoLabel?: string;
  metrics?: { label: string; value: string }[];
}

export const PresentationModePage: React.FC = () => {
  const [currentSlideIndex, setCurrentSlideIndex] = useState<number>(0);

  const slides: Slide[] = [
    {
      id: 1,
      category: 'PROJECT OVERVIEW & IDENTITY',
      title: 'LogCluster V6.2.0 — Autonomous Enterprise Incident Intelligence',
      subtitle: 'Observe. Detect. Understand. Investigate. Verify.',
      points: [
        'INT396 Unsupervised Machine Learning Capstone Project.',
        'Transforms raw distributed microservice log streams into explainable incidents, actionable runbooks, and verified recoveries.',
        'Hardened JWT/RBAC security, dataset tenant isolation, live telemetry fault injection, and hosted background workers.',
        'Complete end-to-end implementation: FastAPI, SQLite WAL, React/TypeScript SPA, and NEXUS Commerce microservice suite.'
      ],
      metrics: [
        { label: 'Unsupervised ML', value: '100% Zero-Label' },
        { label: 'Release Line', value: 'V6.2.0 Verified' },
        { label: 'Cloud Cost', value: '$0 / Free Tier' }
      ],
      demoTarget: '/mission-control',
      demoLabel: 'Launch Mission Control'
    },
    {
      id: 2,
      category: 'RESEARCH CONTRIBUTION',
      title: 'Decisive Academic Defense: Resolving the 5 Core Literature Gaps',
      subtitle: 'Theoretical rigor combined with empirical software engineering',
      points: [
        'Gap 1 (Opacity Void): Solved with distinguishing TF-IDF term extraction and topological service-hop attribution.',
        'Gap 2 (Alert Storms): Solved via multi-hop causal time-window correlation into unified incident candidates.',
        'Gap 3 (Recovery Void): Closed-loop recovery verification against 2σ baseline bounds.',
        'Gap 4 (Usability Divide): Self-contained turnkey product replacing fragmented Python scripts.',
        'Gap 5 (Interactive Pedagogy): 8-stage live ML Execution Lab with pairwise arithmetic.'
      ],
      demoTarget: '/research',
      demoLabel: 'View Research Contributions'
    },
    {
      id: 3,
      category: 'SYSTEM ARCHITECTURE',
      title: 'Microservices & Distributed Telemetry Engine',
      subtitle: 'High-throughput SSE buffer with worker fencing & continuous peak RSS sampling',
      points: [
        'NEXUS Simulator emulates 5 distributed services: API Gateway, Auth, Order, Payment, and DB.',
        'Circular memory buffer (2000 events) delivers sub-second Server-Sent Events without external brokers.',
        'Monotonically incremented fencing tokens prevent zombie workers from corrupting DB state.',
        'ContinuousMemorySampler daemon polls RSS every 10ms during 100k log benchmarks.'
      ],
      metrics: [
        { label: 'Microservices', value: '5 Services' },
        { label: 'Buffer Capacity', value: '2,000 Events' },
        { label: 'SSE Latency', value: '< 50ms' }
      ],
      demoTarget: '/nexus',
      demoLabel: 'Open NEXUS Simulator'
    },
    {
      id: 4,
      category: 'MACHINE LEARNING CORE',
      title: 'Unsupervised Anomaly Detection & Adaptive Baselines',
      subtitle: 'Statistical drift scoring coupled with high-dimensional isolation forests',
      points: [
        'Behavior Baselines compute parametric distributions (μ, σ) for error rates and anomaly scores.',
        'Total Variation Distance (TVD) and Earth Mover bounds detect silent distribution drifts.',
        '7-State Operational Classifier (NORMAL, INCIDENT, ELEVATED_ERROR, ABNORMAL_SERVICE, RECOVERING).',
        'Model Advisor matches sample size and vocabulary sparsity to optimal O(N log N) algorithms.'
      ],
      demoTarget: '/baselines',
      demoLabel: 'Inspect Baselines'
    },
    {
      id: 5,
      category: 'INCIDENT INTELLIGENCE & SRE',
      title: 'Autonomous Correlation, SRE Runbooks & Recovery',
      subtitle: 'Deterministic troubleshooting guidance with closed-loop statistical verification',
      points: [
        'Incident Correlation groups related anomalies by time-proximity and directed service topology.',
        'Why This Incident? engine surfaces verbatim evidence and distinguishing vocabulary.',
        'Deterministic SRE Knowledge Base (KB-DB-001, KB-PAY-002, etc.) supplies verified mitigation commands.',
        'Recovery Engine verifies that error rate and anomaly scores remain within 2σ bounds for 30 samples.'
      ],
      demoTarget: '/incidents',
      demoLabel: 'Investigate Incidents'
    },
    {
      id: 6,
      category: 'INTERACTIVE WALKTHROUGH',
      title: 'The 5-Phase Closed-Loop Incident Lab',
      subtitle: 'Interactive demonstration of the complete incident lifecycle in real time',
      points: [
        'Phase 1: Calibrate steady-state operational baseline.',
        'Phase 2: Inject synthetic enterprise failure (e.g. DB Pool Exhaustion).',
        'Phase 3: Unsupervised ML detects TVD drift and anomaly spike.',
        'Phase 4: SRE Runbook matches deterministic resolution steps.',
        'Phase 5: Closed-loop recovery verification validates system recovery.'
      ],
      demoTarget: '/incident-lab',
      demoLabel: 'Launch Incident Lab'
    }
  ];

  const currentSlide = slides[currentSlideIndex];

  const nextSlide = () => {
    if (currentSlideIndex < slides.length - 1) {
      setCurrentSlideIndex(currentSlideIndex + 1);
    }
  };

  const prevSlide = () => {
    if (currentSlideIndex > 0) {
      setCurrentSlideIndex(currentSlideIndex - 1);
    }
  };

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-6">
      {/* Top Controls */}
      <div className="flex items-center justify-between border-b border-gray-800 pb-4">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-purple-500/10 border border-purple-500/30 rounded-xl">
            <Presentation className="w-5 h-5 text-purple-400" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white tracking-tight">Presentation & Defense Mode</h1>
            <p className="text-xs text-gray-400">INT396 Viva Exam Defense Presentation Deck</p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span className="text-xs font-mono text-gray-400 mr-2">
            Slide {currentSlideIndex + 1} of {slides.length}
          </span>
          <button
            onClick={prevSlide}
            disabled={currentSlideIndex === 0}
            className="p-2 bg-gray-800 hover:bg-gray-700 disabled:opacity-40 text-gray-200 rounded-lg transition"
          >
            <ChevronLeft className="w-5 h-5" />
          </button>
          <button
            onClick={nextSlide}
            disabled={currentSlideIndex === slides.length - 1}
            className="p-2 bg-gray-800 hover:bg-gray-700 disabled:opacity-40 text-gray-200 rounded-lg transition"
          >
            <ChevronRight className="w-5 h-5" />
          </button>
        </div>
      </div>

      {/* Main Slide Card */}
      <div className="p-8 md:p-12 bg-gray-900 border border-gray-800 rounded-3xl relative overflow-hidden min-h-[500px] flex flex-col justify-between shadow-2xl">
        <div className="absolute top-0 right-0 w-80 h-80 bg-purple-500/5 rounded-full blur-3xl pointer-events-none" />

        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono font-bold tracking-wider px-3 py-1 bg-purple-500/10 border border-purple-500/30 text-purple-400 rounded-md">
              {currentSlide.category}
            </span>
            <span className="text-xs font-mono text-gray-500">INT396 CAPSTONE</span>
          </div>

          <div>
            <h2 className="text-2xl md:text-3xl font-extrabold text-white tracking-tight leading-tight">
              {currentSlide.title}
            </h2>
            <p className="text-sm md:text-base text-gray-400 mt-2 font-medium">
              {currentSlide.subtitle}
            </p>
          </div>

          <div className="space-y-3 pt-4">
            {currentSlide.points.map((pt, idx) => (
              <div key={idx} className="flex items-start gap-3">
                <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
                <span className="text-sm md:text-base text-gray-200 leading-relaxed">{pt}</span>
              </div>
            ))}
          </div>

          {currentSlide.metrics && (
            <div className="grid grid-cols-3 gap-4 pt-6 border-t border-gray-800/80">
              {currentSlide.metrics.map((m, idx) => (
                <div key={idx} className="p-4 bg-gray-950/60 rounded-xl border border-gray-800">
                  <span className="text-xs text-gray-400 uppercase font-mono block">{m.label}</span>
                  <span className="text-lg md:text-xl font-bold text-cyan-300 mt-1 block">{m.value}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Slide Footer Action */}
        <div className="pt-8 border-t border-gray-800/80 flex items-center justify-between">
          <div className="flex gap-1.5">
            {slides.map((_, idx) => (
              <button
                key={idx}
                onClick={() => setCurrentSlideIndex(idx)}
                className={`h-2 rounded-full transition-all ${
                  idx === currentSlideIndex ? 'w-8 bg-purple-500' : 'w-2 bg-gray-700 hover:bg-gray-600'
                }`}
              />
            ))}
          </div>

          {currentSlide.demoTarget && (
            <a
              href={currentSlide.demoTarget}
              target="_blank"
              rel="noreferrer"
              className="flex items-center gap-2 px-4 py-2 bg-purple-600 hover:bg-purple-500 text-white rounded-xl text-xs font-semibold transition shadow-lg shadow-purple-950/40"
            >
              <ExternalLink className="w-4 h-4" />
              {currentSlide.demoLabel || 'Launch Demo'}
            </a>
          )}
        </div>
      </div>
    </div>
  );
};

export default PresentationModePage;
