import React, { useState, useEffect } from 'react';
import {
  Server,
  Play,
  Square,
  Sliders,
  AlertTriangle,
  CheckCircle2,
  RefreshCw,
  Zap,
  Activity,
  ArrowRight,
  Database,
  Shield,
  CreditCard,
  ShoppingCart,
  Globe,
  Radio
} from 'lucide-react';
import { api } from '../services/api';

interface ServiceNode {
  name: string;
  role: string;
  icon: any;
  status: 'healthy' | 'degraded' | 'critical';
  latency: string;
  errorRate: string;
}

export const NexusDemoPage: React.FC = () => {
  const [nexusStatus, setNexusStatus] = useState<any>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [rate, setRate] = useState<number>(5);
  const [selectedDuration, setSelectedDuration] = useState<number>(45);
  const [actionNotice, setActionNotice] = useState<string>('');
  const [actionInProgress, setActionInProgress] = useState<boolean>(false);

  useEffect(() => {
    fetchStatus();
    const interval = setInterval(fetchStatus, 3000);
    return () => clearInterval(interval);
  }, []);

  const fetchStatus = async () => {
    try {
      const data = await api.getNexusStatus();
      setNexusStatus(data);
      if (data?.rate_per_sec) {
        setRate(data.rate_per_sec);
      }
    } catch (err: any) {
      console.error('Failed to get NEXUS status:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleStart = async () => {
    try {
      setActionInProgress(true);
      setActionNotice('');
      await api.startNexus(rate);
      setActionNotice(`NEXUS Simulator started at ${rate} events/sec.`);
      await fetchStatus();
    } catch (err: any) {
      setActionNotice('Start error: ' + (err.message || 'Failed to start simulator'));
    } finally {
      setActionInProgress(false);
    }
  };

  const handleStop = async () => {
    try {
      setActionInProgress(true);
      setActionNotice('');
      await api.stopNexus();
      setActionNotice('NEXUS Simulator stopped.');
      await fetchStatus();
    } catch (err: any) {
      setActionNotice('Stop error: ' + (err.message || 'Failed to stop simulator'));
    } finally {
      setActionInProgress(false);
    }
  };

  const handleInjectScenario = async (scenarioKey: string, scenarioName: string) => {
    try {
      setActionInProgress(true);
      setActionNotice('');
      await api.setNexusScenario(scenarioKey, selectedDuration);
      setActionNotice(`Injected Scenario [${scenarioName}] for ${selectedDuration}s.`);
      await fetchStatus();
    } catch (err: any) {
      setActionNotice('Injection error: ' + (err.message || 'Failed to inject scenario'));
    } finally {
      setActionInProgress(false);
    }
  };

  const isRunning = nexusStatus?.running || false;
  const currentScenario = nexusStatus?.current_scenario || 'NORMAL';

  // Determine topology node status based on current scenario
  const getServiceStatus = (serviceName: string): { status: 'healthy' | 'degraded' | 'critical'; latency: string; errorRate: string } => {
    if (!isRunning) return { status: 'healthy', latency: '12ms', errorRate: '0.0%' };

    switch (currentScenario.toUpperCase()) {
      case 'DATABASE_CONNECTION_POOL_EXHAUSTION':
      case 'DB_POOL_EXHAUSTION':
        if (serviceName === 'db-service') return { status: 'critical', latency: '4800ms', errorRate: '68.4%' };
        if (serviceName === 'order-service') return { status: 'degraded', latency: '2100ms', errorRate: '35.0%' };
        break;
      case 'PAYMENT_GATEWAY_OUTAGE':
      case 'PAYMENT_TIMEOUT':
        if (serviceName === 'payment-service') return { status: 'critical', latency: '5200ms', errorRate: '82.1%' };
        if (serviceName === 'order-service') return { status: 'degraded', latency: '3400ms', errorRate: '40.2%' };
        break;
      case 'AUTH_BRUTE_FORCE_ATTACK':
      case 'AUTH_JWT_FLOOD':
        if (serviceName === 'auth-service') return { status: 'critical', latency: '1850ms', errorRate: '74.5%' };
        if (serviceName === 'api-gateway') return { status: 'degraded', latency: '650ms', errorRate: '25.0%' };
        break;
      case 'API_LATENCY_BURST':
      case 'CASCADING_FAILURE':
        return { status: 'critical', latency: '4200ms', errorRate: '58.0%' };
      case 'INVENTORY_RACE_CONDITION':
      case 'INVENTORY_DEADLOCK':
        if (serviceName === 'order-service' || serviceName === 'db-service') return { status: 'critical', latency: '3900ms', errorRate: '62.0%' };
        break;
      default:
        return { status: 'healthy', latency: `${Math.floor(Math.random() * 20 + 15)}ms`, errorRate: '0.2%' };
    }
    return { status: 'healthy', latency: `${Math.floor(Math.random() * 20 + 15)}ms`, errorRate: '0.2%' };
  };

  const services: ServiceNode[] = [
    { name: 'api-gateway', role: 'Ingress Routing & TLS Termination', icon: Globe, ...getServiceStatus('api-gateway') },
    { name: 'auth-service', role: 'Token Verification & RBAC', icon: Shield, ...getServiceStatus('auth-service') },
    { name: 'order-service', role: 'Transactional Checkout & Cart', icon: ShoppingCart, ...getServiceStatus('order-service') },
    { name: 'payment-service', role: 'Third-Party PSP Integrator', icon: CreditCard, ...getServiceStatus('payment-service') },
    { name: 'db-service', role: 'PostgreSQL Relational Storage & Pool', icon: Database, ...getServiceStatus('db-service') },
  ];

  const scenarios = [
    {
      id: 'DATABASE_CONNECTION_POOL_EXHAUSTION',
      title: 'DB Connection Pool Exhaustion',
      severity: 'CRITICAL',
      badgeClass: 'bg-red-500/10 text-red-400 border-red-500/30',
      description: 'Simulates active connections hitting max pool limit (50/50), causing SQL timeouts and cascading order failures.',
      service: 'db-service'
    },
    {
      id: 'PAYMENT_GATEWAY_OUTAGE',
      title: 'Payment Gateway Upstream Outage',
      severity: 'CRITICAL',
      badgeClass: 'bg-amber-500/10 text-amber-400 border-amber-500/30',
      description: 'Injects 5000ms upstream PSP latency, triggering client-side timeouts and payment gateway circuit breaks.',
      service: 'payment-service'
    },
    {
      id: 'AUTH_BRUTE_FORCE_ATTACK',
      title: 'Auth Service Brute-Force & Token Flood',
      severity: 'HIGH',
      badgeClass: 'bg-amber-500/10 text-amber-400 border-amber-500/30',
      description: 'Flood of expired or malformed JWT bearer tokens causing signature re-computation storms.',
      service: 'auth-service'
    },
    {
      id: 'API_LATENCY_BURST',
      title: 'API Gateway Latency Burst',
      severity: 'MEDIUM',
      badgeClass: 'bg-yellow-500/10 text-yellow-400 border-yellow-500/30',
      description: 'Multi-hop failure propagation across API Gateway, Order Service, and DB Pool simultaneously.',
      service: 'all-services'
    },
    {
      id: 'INVENTORY_RACE_CONDITION',
      title: 'Inventory Mutex Row-Lock Contention',
      severity: 'HIGH',
      badgeClass: 'bg-yellow-500/10 text-yellow-400 border-yellow-500/30',
      description: 'Concurrent transactional SKU locks creating transaction deadlocks and rollback anomalies.',
      service: 'order-service'
    },
    {
      id: 'NORMAL',
      title: 'Return to Steady-State Normal',
      severity: 'HEALTHY',
      badgeClass: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30',
      description: 'Clears all fault flags, restoring normal baseline traffic and sub-30ms latency responses.',
      service: 'all-services'
    }
  ];

  return (
    <div className="p-6 space-y-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 border-b border-gray-800 pb-5">
        <div>
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-indigo-500/10 border border-indigo-500/30 rounded-xl">
              <Server className="w-6 h-6 text-indigo-400" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-white tracking-tight">NEXUS Enterprise Microservice Simulator</h1>
              <p className="text-sm text-gray-400">
                Autonomous 5-microservice distributed telemetry simulator with fault injection and closed-loop verification
              </p>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className={`px-3 py-1.5 rounded-full border text-xs font-semibold flex items-center gap-2 ${
            isRunning
              ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400'
              : 'bg-gray-800 border-gray-700 text-gray-400'
          }`}>
            <span className={`w-2 h-2 rounded-full ${isRunning ? 'bg-emerald-400 animate-pulse' : 'bg-gray-500'}`} />
            {isRunning ? `RUNNING (${rate} EPS)` : 'SIMULATOR IDLE'}
          </div>

          {isRunning ? (
            <button
              onClick={handleStop}
              disabled={actionInProgress}
              className="flex items-center gap-2 px-3.5 py-2 bg-red-600 hover:bg-red-500 disabled:bg-gray-700 text-white rounded-lg text-sm font-medium transition"
            >
              <Square className="w-4 h-4" /> Stop Simulator
            </button>
          ) : (
            <button
              onClick={handleStart}
              disabled={actionInProgress}
              className="flex items-center gap-2 px-3.5 py-2 bg-indigo-600 hover:bg-indigo-500 disabled:bg-gray-700 text-white rounded-lg text-sm font-medium transition"
            >
              <Play className="w-4 h-4" /> Start Generator
            </button>
          )}
        </div>
      </div>

      {actionNotice && (
        <div className="p-3 bg-indigo-950/40 border border-indigo-800/60 rounded-lg text-sm text-indigo-300 flex items-center justify-between">
          <span>{actionNotice}</span>
          <button onClick={() => setActionNotice('')} className="text-xs text-indigo-400 hover:text-white">Dismiss</button>
        </div>
      )}

      {/* Simulator Control & Telemetry Bar */}
      <div className="p-5 bg-gray-900 border border-gray-800 rounded-2xl grid grid-cols-1 md:grid-cols-4 gap-6 items-center">
        <div>
          <span className="text-xs font-semibold text-gray-400 uppercase tracking-wider">Traffic Rate: {rate} EPS</span>
          <input
            type="range"
            min={1}
            max={50}
            value={rate}
            onChange={async (e) => {
              const nextRate = Number(e.target.value);
              setRate(nextRate);
              if (isRunning) {
                try {
                  await api.setNexusRate(nextRate);
                  setActionNotice(`Adjusted NEXUS traffic rate to ${nextRate} EPS.`);
                } catch (err: any) {
                  setActionNotice('Rate update error: ' + (err?.message || 'Unable to update EPS'));
                }
              }
            }}
            className="w-full mt-2 accent-indigo-500 cursor-pointer"
          />
          <div className="flex justify-between text-xs text-gray-400 mt-1">
            <span>1 EPS (Light)</span>
            <span>25 EPS</span>
            <span>50 EPS (Stress)</span>
          </div>
        </div>

        <div>
          <span className="text-xs font-semibold text-gray-400 uppercase tracking-wider">Fault Duration</span>
          <select
            value={selectedDuration}
            onChange={(e) => setSelectedDuration(Number(e.target.value))}
            className="w-full mt-1.5 bg-gray-950 border border-gray-800 text-sm text-gray-200 rounded-lg px-3 py-2 focus:outline-none focus:ring-1 focus:ring-indigo-500"
          >
            <option value={15}>15 Seconds</option>
            <option value={30}>30 Seconds</option>
            <option value={45}>45 Seconds (Standard)</option>
            <option value={60}>60 Seconds</option>
            <option value={120}>120 Seconds (Extended)</option>
          </select>
        </div>

        <div>
          <span className="text-xs font-semibold text-gray-400 uppercase tracking-wider">Active Fault Scenario</span>
          <div className="text-base font-bold text-white mt-1 capitalize flex items-center gap-2">
            <Radio className="w-4 h-4 text-indigo-400 animate-pulse" />
            {currentScenario.replace(/_/g, ' ')}
          </div>
          <p className="text-xs text-gray-400 mt-0.5">
            {currentScenario === 'NORMAL' || currentScenario === 'steady_state' ? 'Healthy nominal telemetry' : 'Synthetic anomaly active'}
          </p>
        </div>

        <div className="flex flex-col gap-2">
          <a
            href="/live-stream"
            className="px-3.5 py-2 bg-gray-800 hover:bg-gray-700 text-gray-200 text-xs font-medium rounded-lg text-center transition flex items-center justify-center gap-1.5"
          >
            <Activity className="w-4 h-4 text-blue-400" /> Open Live Stream
          </a>
          <a
            href="/incidents"
            className="px-3.5 py-2 bg-gray-800 hover:bg-gray-700 text-gray-200 text-xs font-medium rounded-lg text-center transition flex items-center justify-center gap-1.5"
          >
            <AlertTriangle className="w-4 h-4 text-amber-400" /> Correlated Incidents
          </a>
        </div>
      </div>

      {/* 5-Microservice Interactive Topology Grid */}
      <div className="space-y-3">
        <h3 className="text-sm font-semibold text-gray-400 uppercase tracking-wider">NEXUS Distributed Topology</h3>
        <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
          {services.map((svc) => {
            const Icon = svc.icon;
            const isCrit = svc.status === 'critical';
            const isDeg = svc.status === 'degraded';
            return (
              <div
                key={svc.name}
                className={`p-4 rounded-xl border transition-all ${
                  isCrit
                    ? 'bg-red-950/20 border-red-500/50 shadow-lg shadow-red-950/30'
                    : isDeg
                    ? 'bg-amber-950/20 border-amber-500/50 shadow-lg shadow-amber-950/30'
                    : 'bg-gray-900 border-gray-800'
                }`}
              >
                <div className="flex items-center justify-between mb-3">
                  <div className={`p-2 rounded-lg ${
                    isCrit ? 'bg-red-500/20 text-red-400' : isDeg ? 'bg-amber-500/20 text-amber-400' : 'bg-gray-800 text-gray-300'
                  }`}>
                    <Icon className="w-5 h-5" />
                  </div>
                  <span className={`text-[10px] font-mono px-2 py-0.5 rounded-full font-bold uppercase ${
                    isCrit ? 'bg-red-500/20 text-red-400 border border-red-500/30' : isDeg ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30' : 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                  }`}>
                    {svc.status}
                  </span>
                </div>

                <div className="text-sm font-bold text-white font-mono">{svc.name}</div>
                <div className="text-[11px] text-gray-400 mt-0.5 line-clamp-1">{svc.role}</div>

                <div className="mt-3 pt-3 border-t border-gray-800/80 grid grid-cols-2 gap-2 text-xs font-mono">
                  <div>
                    <span className="text-[10px] text-gray-400 block">Latency</span>
                    <span className={isCrit ? 'text-red-400 font-bold' : isDeg ? 'text-amber-400 font-bold' : 'text-emerald-400'}>
                      {svc.latency}
                    </span>
                  </div>
                  <div>
                    <span className="text-[10px] text-gray-400 block">Error Rate</span>
                    <span className={isCrit ? 'text-red-400 font-bold' : isDeg ? 'text-amber-400 font-bold' : 'text-gray-300'}>
                      {svc.errorRate}
                    </span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Scenario Injection Catalog */}
      <div className="space-y-3">
        <h3 className="text-sm font-semibold text-gray-400 uppercase tracking-wider">Enterprise Fault Injection Catalog</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {scenarios.map((sc) => {
            const isCurrent = currentScenario === sc.id;
            return (
              <div
                key={sc.id}
                className={`p-4 rounded-xl border transition flex flex-col justify-between ${
                  isCurrent
                    ? 'bg-indigo-950/30 border-indigo-500/60 ring-1 ring-indigo-500'
                    : 'bg-gray-900 border-gray-800 hover:border-gray-700'
                }`}
              >
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <span className={`text-[10px] font-mono px-2 py-0.5 rounded border font-semibold ${sc.badgeClass}`}>
                      {sc.severity}
                    </span>
                    <span className="text-xs font-mono text-gray-400">{sc.service}</span>
                  </div>

                  <h4 className="text-sm font-bold text-white mb-1.5">{sc.title}</h4>
                  <p className="text-xs text-gray-400 leading-relaxed">{sc.description}</p>
                </div>

                <div className="mt-4 pt-3 border-t border-gray-800/80 flex items-center justify-between">
                  <span className="text-[11px] text-gray-400 font-mono">Duration: {selectedDuration}s</span>
                  <button
                    onClick={() => handleInjectScenario(sc.id, sc.title)}
                    disabled={actionInProgress || !isRunning}
                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition ${
                      isCurrent
                        ? 'bg-emerald-600 text-white'
                        : 'bg-indigo-600/80 hover:bg-indigo-600 text-white disabled:bg-gray-800 disabled:text-gray-600'
                    }`}
                  >
                    <Zap className="w-3.5 h-3.5" />
                    {isCurrent ? 'Active Now' : 'Inject Fault'}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};

export default NexusDemoPage;
