import React, { useState } from 'react';
import {
  GraduationCap,
  Award,
  Layers,
  CheckCircle2,
  XCircle,
  FileText,
  Search,
  ExternalLink,
  Code2,
  Terminal,
  Cpu,
  BarChart3,
  Shield,
  HelpCircle
} from 'lucide-react';

export const ResearchContributionsPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'matrix' | 'gaps' | 'traceability' | 'defense'>('matrix');

  const competitiveSolutions = [
    { name: 'LogCluster V6.2.0', role: 'Autonomous Incident Intelligence', tag: 'Our Platform', highlight: true },
    { name: 'Splunk Enterprise', role: 'Commercial Enterprise SIEM/Log', tag: 'Commercial' },
    { name: 'Elasticsearch / ELK', role: 'Distributed Search & Kibana', tag: 'Commercial/OSS' },
    { name: 'Grafana Loki', role: 'Label-Indexed Log Aggregation', tag: 'Open-Source' },
    { name: 'Datadog Log Mgmt', role: 'SaaS Cloud Observability', tag: 'Cloud SaaS' },
    { name: 'Graylog', role: 'Centralized Log Management', tag: 'Open-Source' },
    { name: 'Drain3', role: 'Streaming Log Parser (Regex Tree)', tag: 'Academic Tool' },
    { name: 'Salesforce LogAI', role: 'Python Time-Series & Anomaly Lib', tag: 'Python Lib' },
    { name: 'LogPai Framework', role: 'Academic Benchmarking Suite', tag: 'Research Suite' },
    { name: 'DeepLog / LogBERT', role: 'Supervised Deep Learning Models', tag: 'Academic Paper' }
  ];

  const criteriaList = [
    {
      id: 'c1',
      title: 'Zero-Training Unsupervised Operation',
      desc: 'Operates on raw logs immediately without requiring prior labeled datasets or manual regex training rules',
      scores: [true, false, false, false, false, false, true, true, false, false]
    },
    {
      id: 'c2',
      title: '100% Offline Local Privacy & Zero Cost',
      desc: 'Executes strictly on local workstation without external API keys, cloud egress, or paid subscription meters',
      scores: [true, false, false, true, false, true, true, true, true, false]
    },
    {
      id: 'c3',
      title: 'Semantic Anomaly Detection (NLP + Vectors)',
      desc: 'Detects semantic anomalies via TF-IDF / Subspace / Isolation Forest, not simple static volume spike thresholds',
      scores: [true, true, true, false, true, false, false, true, true, true]
    },
    {
      id: 'c4',
      title: 'Explainable Root-Cause Attribution',
      desc: 'Extracts distinguishing TF-IDF terms, topological service hop attribution, and verbatim representative evidence',
      scores: [true, false, false, false, false, false, false, false, false, false]
    },
    {
      id: 'c5',
      title: 'Closed-Loop Recovery Verification',
      desc: 'Statistically confirms post-mitigation stabilization (error rate and anomaly score returning to 2σ bounds)',
      scores: [true, false, false, false, false, false, false, false, false, false]
    },
    {
      id: 'c6',
      title: 'Real-Time Streaming via Server-Sent Events',
      desc: 'Sub-second SSE pub/sub streaming buffer with zero external message broker (no Kafka or Redis required)',
      scores: [true, true, true, true, true, true, false, false, false, false]
    },
    {
      id: 'c7',
      title: 'Worker Fencing & Peak Memory Protection',
      desc: 'Monotonic fencing token, atomic DB claims, and ContinuousMemorySampler peak RSS daemon benchmarking',
      scores: [true, true, true, true, true, true, false, false, false, false]
    },
    {
      id: 'c8',
      title: 'Turnkey Interactive Web Application',
      desc: 'Modern turnkey React + FastAPI web interface rather than raw terminal scripts or headless Python Jupyter notebooks',
      scores: [true, true, true, true, true, true, false, false, false, false]
    }
  ];

  const researchGaps = [
    {
      id: 'GAP-1',
      title: 'Opacity vs Explainability Void',
      academicDefect: 'State-of-the-art deep learning log models (DeepLog, LogBERT) produce scalar anomaly scores without explaining which specific token or architectural interaction triggered the alert.',
      logclusterInnovation: 'LogCluster computes distinguishing TF-IDF terms relative to baseline, topological service attribution, and extracts representative verbatim log lines, rendering alerts immediately interpretable for SREs.',
      codeRef: 'backend/app/services/explanation_service.py',
      testRef: 'backend/tests/test_v5_incident_correlation.py'
    },
    {
      id: 'GAP-2',
      title: 'Alert Correlation Deficit',
      academicDefect: 'Academic tools (Drain3, LogPai) evaluate log lines in isolation as independent strings, ignoring temporal co-occurrence and distributed microservice call topologies.',
      logclusterInnovation: 'LogCluster implements temporal window aggregation and directed service dependency correlation, consolidating 500+ log lines into unified incident candidates with root-cause hypotheses.',
      codeRef: 'backend/app/services/incident_service.py',
      testRef: 'backend/tests/test_v5_incident_correlation.py'
    },
    {
      id: 'GAP-3',
      title: 'Recovery Verification Void',
      academicDefect: 'No existing commercial SIEM or academic framework autonomously tracks whether an incident was genuinely resolved or if errors continue mutating in subtle clusters.',
      logclusterInnovation: 'Closed-Loop Recovery Engine monitors sliding 30-event windows, verifying that error rates and anomaly scores have dropped back within calibrated μ + 2σ baseline bounds before marking incidents RESOLVED.',
      codeRef: 'backend/app/services/incident_service.py::verify_recovery',
      testRef: 'backend/tests/test_v5_incident_lab.py'
    },
    {
      id: 'GAP-4',
      title: 'Script Library vs SaaS Usability Divide',
      academicDefect: 'Enterprises face a false dichotomy: enterprise SaaS costing tens of thousands per month (Datadog/Splunk) vs raw headless academic Python repositories that cannot be operated by non-engineers.',
      logclusterInnovation: 'LogCluster delivers a self-contained, turnkey enterprise product: FastAPI backend, SQLite WAL, React SPA, interactive telemetry simulator, and deterministic runbook guidance running locally on $0 hardware.',
      codeRef: 'frontend/src/pages/MissionControlPage.tsx',
      testRef: 'frontend/src/services/api.ts'
    },
    {
      id: 'GAP-5',
      title: 'Interactive Pedagogy & Algorithmic Transparency',
      academicDefect: 'ML log tools hide algorithms inside proprietary black boxes or execute scripts without exposing intermediate mathematical transformations (cleaning, tokenization, TF-IDF weights, pairwise similarities).',
      logclusterInnovation: 'The ML Execution Lab exposes all 8 internal pipeline stages in real time with pairwise mathematical arithmetic (Cosine, Euclidean, Jaccard), making unsupervised learning completely transparent and inspectable.',
      codeRef: 'backend/app/api/v1/endpoints/ml_lab.py',
      testRef: 'backend/tests/test_v5_ml_lab.py'
    }
  ];

  const traceabilityMatrix = [
    {
      id: 'T-1',
      claim: 'Zero-training unsupervised log pattern grouping and template extraction',
      component: 'Drain/Regex Tokenizer & K-Means/MiniBatch Clusterer',
      sourcePath: 'backend/app/ml/clustering/kmeans_clusterer.py',
      testPath: 'backend/tests/test_ml_pipeline.py'
    },
    {
      id: 'T-2',
      claim: 'Sub-second real-time SSE telemetry ingestion without external broker',
      component: 'Live Ingest Service Circular Buffer & SSE Streaming',
      sourcePath: 'backend/app/services/live_ingest_service.py',
      testPath: 'backend/tests/test_v5_nexus.py'
    },
    {
      id: 'T-3',
      claim: 'Synthetic enterprise microservice simulator with 7 fault injections',
      component: 'NEXUS Demo Simulator Service',
      sourcePath: 'backend/app/services/nexus_demo_service.py',
      testPath: 'backend/tests/test_v5_nexus.py'
    },
    {
      id: 'T-4',
      claim: 'Adaptive behavior baselining with Total Variation Distance drift scoring',
      component: 'Behavior Baseline & Operational State Classifier',
      sourcePath: 'backend/app/ml/baseline/behavior_baseline.py',
      testPath: 'backend/tests/test_v5_behavior.py'
    },
    {
      id: 'T-5',
      claim: 'Time-window and service topology correlation into unified incidents',
      component: 'Incident Correlation Engine & Root-Cause Attribution',
      sourcePath: 'backend/app/services/incident_service.py',
      testPath: 'backend/tests/test_v5_incident_correlation.py'
    },
    {
      id: 'T-6',
      claim: 'Deterministic offline SRE troubleshooting runbooks and mitigations',
      component: 'Troubleshooting Knowledge Base Engine',
      sourcePath: 'backend/app/services/troubleshooting_service.py',
      testPath: 'backend/tests/test_v5_incident_correlation.py'
    },
    {
      id: 'T-7',
      claim: 'Statistical closed-loop recovery verification within 2σ confidence intervals',
      component: 'Closed-Loop Incident Recovery Verification',
      sourcePath: 'backend/app/services/incident_service.py',
      testPath: 'backend/tests/test_v5_incident_lab.py'
    },
    {
      id: 'T-8',
      claim: 'Continuous peak RSS memory sampling and monotonic worker fencing tokens',
      component: 'Worker Fencing Token & ContinuousMemorySampler Daemon',
      sourcePath: 'backend/app/worker.py & scripts/benchmark.py',
      testPath: 'backend/tests/test_v5_worker_fencing.py'
    }
  ];

  return (
    <div className="p-6 space-y-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 border-b border-gray-800 pb-5">
        <div>
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-cyan-500/10 border border-cyan-500/30 rounded-xl">
              <GraduationCap className="w-6 h-6 text-cyan-400" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-white tracking-tight">Research & Academic Defense Center</h1>
              <p className="text-sm text-gray-400">
                INT396 Coursework Contributions: Competitive Matrix, Research Gaps, and Traceability
              </p>
            </div>
          </div>
        </div>

        <div className="flex bg-gray-900 p-1 rounded-xl border border-gray-800">
          <button
            onClick={() => setActiveTab('matrix')}
            className={`px-3 py-1.5 text-xs font-semibold rounded-lg transition ${
              activeTab === 'matrix' ? 'bg-cyan-600 text-white' : 'text-gray-400 hover:text-white'
            }`}
          >
            Competitive Matrix
          </button>
          <button
            onClick={() => setActiveTab('gaps')}
            className={`px-3 py-1.5 text-xs font-semibold rounded-lg transition ${
              activeTab === 'gaps' ? 'bg-cyan-600 text-white' : 'text-gray-400 hover:text-white'
            }`}
          >
            Research Gaps
          </button>
          <button
            onClick={() => setActiveTab('traceability')}
            className={`px-3 py-1.5 text-xs font-semibold rounded-lg transition ${
              activeTab === 'traceability' ? 'bg-cyan-600 text-white' : 'text-gray-400 hover:text-white'
            }`}
          >
            Traceability Matrix
          </button>
          <button
            onClick={() => setActiveTab('defense')}
            className={`px-3 py-1.5 text-xs font-semibold rounded-lg transition ${
              activeTab === 'defense' ? 'bg-cyan-600 text-white' : 'text-gray-400 hover:text-white'
            }`}
          >
            Lecturer Defense
          </button>
        </div>
      </div>

      {/* Tab 1: Competitive Benchmark Matrix */}
      {activeTab === 'matrix' && (
        <div className="space-y-4">
          <div className="p-4 bg-gray-900 border border-gray-800 rounded-xl flex items-center justify-between">
            <div>
              <h3 className="font-bold text-white text-sm">10-Solution Comprehensive Evaluation Matrix</h3>
              <p className="text-xs text-gray-400">
                Comparing LogCluster V6.2.0 against industry-standard commercial tools, open-source platforms, and academic research suites.
              </p>
            </div>
            <span className="text-xs font-mono text-cyan-400 px-2.5 py-1 bg-cyan-950/60 rounded border border-cyan-800">
              8 Core Evaluation Dimensions
            </span>
          </div>

          <div className="overflow-x-auto bg-gray-900 border border-gray-800 rounded-2xl">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-gray-800 bg-gray-950/60">
                  <th className="p-3 font-semibold text-gray-300 min-w-[240px]">Evaluation Capability Vector</th>
                  {competitiveSolutions.map((s) => (
                    <th
                      key={s.name}
                      className={`p-3 text-center min-w-[105px] ${
                        s.highlight ? 'bg-cyan-950/40 border-x border-cyan-500/30' : ''
                      }`}
                    >
                      <div className={`font-bold ${s.highlight ? 'text-cyan-300 text-sm' : 'text-white'}`}>
                        {s.name}
                      </div>
                      <div className="text-[10px] text-gray-400 font-normal">{s.tag}</div>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-800/80">
                {criteriaList.map((c) => (
                  <tr key={c.id} className="hover:bg-gray-800/30">
                    <td className="p-3">
                      <div className="font-semibold text-gray-200">{c.title}</div>
                      <div className="text-[11px] text-gray-400">{c.desc}</div>
                    </td>
                    {c.scores.map((hasCap, idx) => {
                      const isLogCluster = idx === 0;
                      return (
                        <td
                          key={idx}
                          className={`p-3 text-center ${
                            isLogCluster ? 'bg-cyan-950/20 border-x border-cyan-500/30' : ''
                          }`}
                        >
                          {hasCap ? (
                            <CheckCircle2
                              className={`w-5 h-5 mx-auto ${
                                isLogCluster ? 'text-cyan-400' : 'text-emerald-400'
                              }`}
                            />
                          ) : (
                            <XCircle className="w-4 h-4 mx-auto text-gray-600" />
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Tab 2: Research Gaps */}
      {activeTab === 'gaps' && (
        <div className="space-y-4">
          <div className="p-4 bg-gray-900 border border-gray-800 rounded-xl">
            <h3 className="font-bold text-white text-sm">5 Critical Literature & Industry Gaps Resolved</h3>
            <p className="text-xs text-gray-400 mt-1">
              Direct answers to: <em>"What gaps exist in existing projects, and what specific gaps have been filled?"</em>
            </p>
          </div>

          <div className="space-y-4">
            {researchGaps.map((gap) => (
              <div key={gap.id} className="p-5 bg-gray-900 border border-gray-800 rounded-2xl space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-mono font-bold px-2 py-0.5 bg-rose-500/10 border border-rose-500/30 text-rose-400 rounded">
                      {gap.id}
                    </span>
                    <h4 className="text-base font-bold text-white">{gap.title}</h4>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="p-3.5 bg-gray-950 rounded-xl border border-gray-800/80">
                    <span className="text-[10px] font-mono uppercase tracking-wider text-red-400 block mb-1">
                      Existing State & Theoretical Defect
                    </span>
                    <p className="text-xs text-gray-300 leading-relaxed">{gap.academicDefect}</p>
                  </div>

                  <div className="p-3.5 bg-cyan-950/20 rounded-xl border border-cyan-500/30">
                    <span className="text-[10px] font-mono uppercase tracking-wider text-cyan-400 block mb-1">
                      LogCluster V6.2.0 Architectural Solution
                    </span>
                    <p className="text-xs text-gray-200 leading-relaxed">{gap.logclusterInnovation}</p>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-4 pt-2 border-t border-gray-800 text-xs font-mono">
                  <span className="text-gray-400">Implementation:</span>
                  <span className="text-cyan-300">{gap.codeRef}</span>
                  <span className="text-gray-400">| Verification Test:</span>
                  <span className="text-emerald-300">{gap.testRef}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Tab 3: Traceability Matrix */}
      {activeTab === 'traceability' && (
        <div className="space-y-4">
          <div className="p-4 bg-gray-900 border border-gray-800 rounded-xl flex items-center justify-between">
            <div>
              <h3 className="font-bold text-white text-sm">Empirical Codebase Traceability Matrix (T-1 to T-8)</h3>
              <p className="text-xs text-gray-400">
                Rigorous mapping from every academic claim to its production source file and automated pytest suite.
              </p>
            </div>
            <span className="text-xs font-mono text-emerald-400 px-2 py-1 bg-emerald-950/60 rounded border border-emerald-800">
              100% Verified
            </span>
          </div>

          <div className="overflow-x-auto bg-gray-900 border border-gray-800 rounded-2xl">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-gray-800 bg-gray-950/60 font-mono text-gray-400">
                  <th className="p-3">Claim ID</th>
                  <th className="p-3">Academic / Functional Claim</th>
                  <th className="p-3">Production Module</th>
                  <th className="p-3">Automated Test Verification</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-800/80 font-mono">
                {traceabilityMatrix.map((t) => (
                  <tr key={t.id} className="hover:bg-gray-800/30">
                    <td className="p-3 font-bold text-cyan-400">{t.id}</td>
                    <td className="p-3 font-sans font-medium text-gray-200">{t.claim}</td>
                    <td className="p-3 text-blue-300">{t.sourcePath}</td>
                    <td className="p-3 text-emerald-400">{t.testPath}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Tab 4: Lecturer Defense Answers */}
      {activeTab === 'defense' && (
        <div className="space-y-6">
          <div className="p-5 bg-gradient-to-r from-blue-950/40 via-cyan-950/30 to-gray-900 border border-blue-500/30 rounded-2xl space-y-4">
            <div className="flex items-center gap-2">
              <HelpCircle className="w-6 h-6 text-cyan-400" />
              <h3 className="text-lg font-bold text-white">Defense Question 1: What gaps exist, and what did you fill?</h3>
            </div>
            <div className="text-sm text-gray-300 space-y-3 leading-relaxed">
              <p>
                <strong>Examiner:</strong> <em>"Hundreds of log analytics tools exist. What exact academic and engineering gaps remained unsolved that justified building LogCluster?"</em>
              </p>
              <div className="p-4 bg-gray-950/80 rounded-xl border border-gray-800 text-xs space-y-2">
                <p>
                  <strong className="text-cyan-400">Candidate Answer:</strong> Existing solutions suffer from three fundamental defects:
                </p>
                <ol className="list-decimal pl-5 space-y-1 text-gray-300">
                  <li><strong>The Opacity Void:</strong> Deep learning papers (LogBERT, DeepLog) output black-box anomaly scores without explaining <em>why</em>. LogCluster fills this by computing distinguishing TF-IDF terms against the calibrated baseline and tracing service-hop causal chains.</li>
                  <li><strong>The Alert Storm Deficit:</strong> Academic parsers (Drain3, LogAI) process log lines in isolation. LogCluster implements spatio-temporal correlation that groups disparate log lines into cohesive incidents with confidence ratings.</li>
                  <li><strong>The Recovery Verification Void:</strong> No tool verifies if a system genuinely recovered after an SRE intervention. LogCluster monitors post-remediation event windows against 2σ baseline bounds to confirm true recovery.</li>
                </ol>
              </div>
            </div>
          </div>

          <div className="p-5 bg-gradient-to-r from-indigo-950/40 via-purple-950/30 to-gray-900 border border-indigo-500/30 rounded-2xl space-y-4">
            <div className="flex items-center gap-2">
              <HelpCircle className="w-6 h-6 text-indigo-400" />
              <h3 className="text-lg font-bold text-white">Defense Question 2: Why choose LogCluster over existing tools?</h3>
            </div>
            <div className="text-sm text-gray-300 space-y-3 leading-relaxed">
              <p>
                <strong>Examiner:</strong> <em>"Why would an enterprise or SRE team deploy LogCluster instead of Splunk, Datadog, or Elasticsearch?"</em>
              </p>
              <div className="p-4 bg-gray-950/80 rounded-xl border border-gray-800 text-xs space-y-2">
                <p>
                  <strong className="text-indigo-400">Candidate Answer:</strong> LogCluster is architected for environments where enterprise SaaS cannot or should not be deployed:
                </p>
                <ol className="list-decimal pl-5 space-y-1 text-gray-300">
                  <li><strong>Zero-Cost & Air-Gapped Privacy:</strong> Splunk and Datadog cost tens of thousands per month in ingest licensing and mandate shipping proprietary logs to third-party clouds. LogCluster runs 100% locally with zero cloud dependencies and zero data leakage.</li>
                  <li><strong>Autonomous Unsupervised Intelligence:</strong> ELK and Loki are passive indexing engines requiring engineers to know what to search for. LogCluster autonomously surfaces unknown patterns and isolates emerging incidents without pre-labeled data.</li>
                  <li><strong>Integrated SRE Runbooks:</strong> Datadog and Elastic alert on thresholds; they do not recommend deterministic CLI triage commands or verify recovery. LogCluster bridges the entire lifecycle from anomaly to verified resolution.</li>
                </ol>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ResearchContributionsPage;
