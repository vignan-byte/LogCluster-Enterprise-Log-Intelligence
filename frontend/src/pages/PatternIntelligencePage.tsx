import React, { useState, useEffect } from 'react';
import { api } from '../services/api';
import { PatternAnalysis, IncidentCandidate, InvestigationNote } from '../types';
import {
  Layers,
  ShieldAlert,
  FileCheck,
  Search,
  Filter,
  Plus,
  Trash2,
  Clock,
  Tag,
  AlertCircle,
  CheckCircle2,
  HelpCircle,
  Flame,
  Activity
} from 'lucide-react';

interface PatternIntelligencePageProps {
  activeDatasetId: string;
}

export const PatternIntelligencePage: React.FC<PatternIntelligencePageProps> = ({ activeDatasetId }) => {
  const [activeTab, setActiveTab] = useState<'templates' | 'incidents' | 'notes'>('templates');
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // Data states
  const [patterns, setPatterns] = useState<PatternAnalysis | null>(null);
  const [incidents, setIncidents] = useState<IncidentCandidate[]>([]);
  const [notes, setNotes] = useState<InvestigationNote[]>([]);

  // Filter & Search states
  const [templateSearch, setTemplateSearch] = useState<string>('');
  const [templateFilter, setTemplateFilter] = useState<'all' | 'rare' | 'frequent'>('all');

  // New Note Modal / Form state
  const [newNoteTitle, setNewNoteTitle] = useState<string>('');
  const [newNoteBody, setNewNoteBody] = useState<string>('');
  const [newNoteStatus, setNewNoteStatus] = useState<string>('INVESTIGATING');
  const [isSubmittingNote, setIsSubmittingNote] = useState<boolean>(false);

  const fetchData = async () => {
    if (!activeDatasetId) {
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const [patternsRes, incidentsRes, notesRes] = await Promise.all([
        api.getPatterns(activeDatasetId),
        api.getIncidents(activeDatasetId),
        api.listNotes(activeDatasetId)
      ]);
      setPatterns(patternsRes);
      setIncidents(incidentsRes);
      setNotes(notesRes);
    } catch (err: any) {
      setError(err.message || 'Failed to load pattern intelligence data.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [activeDatasetId]);

  const handleCreateNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newNoteTitle.trim() || !newNoteBody.trim()) return;

    setIsSubmittingNote(true);
    try {
      const created = await api.createNote(activeDatasetId, {
        title: newNoteTitle,
        notes: newNoteBody,
        review_status: newNoteStatus,
        author: 'Security Analyst'
      });
      setNotes([created, ...notes]);
      setNewNoteTitle('');
      setNewNoteBody('');
    } catch (err: any) {
      alert(`Failed to save note: ${err.message}`);
    } finally {
      setIsSubmittingNote(false);
    }
  };

  const handleQuickAddNote = async (title: string, body: string) => {
    try {
      const created = await api.createNote(activeDatasetId, {
        title,
        notes: body,
        review_status: 'INVESTIGATING',
        author: 'Security Analyst'
      });
      setNotes([created, ...notes]);
      setActiveTab('notes');
    } catch (err: any) {
      alert(`Failed to create note: ${err.message}`);
    }
  };

  const handleUpdateStatus = async (noteId: string, status: string) => {
    try {
      const updated = await api.updateNoteStatus(noteId, status);
      setNotes(notes.map(n => n.id === noteId ? updated : n));
    } catch (err: any) {
      alert(`Failed to update status: ${err.message}`);
    }
  };

  const handleDeleteNote = async (noteId: string) => {
    if (!confirm('Are you sure you want to delete this investigation note?')) return;
    try {
      await api.deleteNote(noteId);
      setNotes(notes.filter(n => n.id !== noteId));
    } catch (err: any) {
      alert(`Failed to delete note: ${err.message}`);
    }
  };

  if (!activeDatasetId) {
    return (
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-12 text-center text-slate-400">
        <Layers className="w-12 h-12 mx-auto mb-4 text-slate-600 animate-pulse" />
        <h3 className="text-lg font-semibold text-slate-200">No Dataset Selected</h3>
        <p className="text-sm mt-1">Please select or upload a dataset to begin investigating log patterns.</p>
      </div>
    );
  }

  // Filter templates
  const allTemplates = [
    ...(patterns?.frequent_templates || []).map(t => ({ ...t, isRare: false })),
    ...(patterns?.rare_templates || []).map(t => ({ ...t, isRare: true }))
  ];

  const filteredTemplates = allTemplates.filter(t => {
    const matchesSearch = t.template.toLowerCase().includes(templateSearch.toLowerCase()) ||
                          t.dominant_service.toLowerCase().includes(templateSearch.toLowerCase());
    if (templateFilter === 'rare') return matchesSearch && t.isRare;
    if (templateFilter === 'frequent') return matchesSearch && !t.isRare;
    return matchesSearch;
  });

  return (
    <div className="space-y-6">
      {/* Top Banner */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-800 pb-5">
        <div>
          <div className="flex items-center gap-2">
            <span className="p-1.5 rounded-lg bg-indigo-500/10 border border-indigo-500/20 text-indigo-400">
              <Layers className="w-5 h-5" />
            </span>
            <h1 className="text-2xl font-bold tracking-tight text-white">Pattern & Incident Intelligence</h1>
          </div>
          <p className="text-sm text-slate-400 mt-1">
            Automated template discovery, rare event isolation, temporal incident clustering, and triage workflows.
          </p>
        </div>

        {/* Tab Switcher */}
        <div className="flex items-center gap-1 bg-slate-900 border border-slate-800 p-1 rounded-lg">
          <button
            onClick={() => setActiveTab('templates')}
            className={`flex items-center gap-2 px-3.5 py-1.5 rounded-md text-xs font-semibold transition ${
              activeTab === 'templates'
                ? 'bg-blue-600 text-white shadow'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Layers className="w-3.5 h-3.5" />
            <span>Templates ({patterns?.total_templates || 0})</span>
          </button>
          <button
            onClick={() => setActiveTab('incidents')}
            className={`flex items-center gap-2 px-3.5 py-1.5 rounded-md text-xs font-semibold transition ${
              activeTab === 'incidents'
                ? 'bg-amber-600 text-white shadow'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Flame className="w-3.5 h-3.5" />
            <span>Incidents ({incidents.length})</span>
          </button>
          <button
            onClick={() => setActiveTab('notes')}
            className={`flex items-center gap-2 px-3.5 py-1.5 rounded-md text-xs font-semibold transition ${
              activeTab === 'notes'
                ? 'bg-indigo-600 text-white shadow'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <FileCheck className="w-3.5 h-3.5" />
            <span>Triage Notes ({notes.length})</span>
          </button>
        </div>
      </div>

      {loading && (
        <div className="flex items-center justify-center py-20 text-slate-400">
          <Activity className="w-6 h-6 animate-spin text-blue-500 mr-2" />
          <span>Analyzing log templates and incident candidates...</span>
        </div>
      )}

      {error && (
        <div className="p-4 bg-rose-950/40 border border-rose-800/60 rounded-xl text-rose-300 text-sm flex items-center gap-3">
          <AlertCircle className="w-5 h-5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {!loading && !error && (
        <>
          {/* TAB 1: TEMPLATES & RARE EVENTS */}
          {activeTab === 'templates' && (
            <div className="space-y-6">
              {/* Metric Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
                  <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider block">Total Discovered Templates</span>
                  <div className="text-2xl font-bold text-white mt-1">{patterns?.total_templates || 0}</div>
                  <span className="text-xs text-slate-500 mt-1 block">Extracted across {patterns?.total_logs || 0} logs</span>
                </div>
                <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
                  <span className="text-xs font-semibold text-emerald-400 uppercase tracking-wider block">Frequent Baselines (&gt;3 events)</span>
                  <div className="text-2xl font-bold text-emerald-300 mt-1">{patterns?.frequent_templates.length || 0}</div>
                  <span className="text-xs text-slate-500 mt-1 block">Expected recurring operations</span>
                </div>
                <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
                  <span className="text-xs font-semibold text-rose-400 uppercase tracking-wider block">Rare / Singleton Templates (&le;3 events)</span>
                  <div className="text-2xl font-bold text-rose-300 mt-1">{patterns?.rare_templates.length || 0}</div>
                  <span className="text-xs text-slate-500 mt-1 block">High novelty / potential zero-day patterns</span>
                </div>
              </div>

              {/* Filters */}
              <div className="flex flex-col sm:flex-row gap-3 items-center justify-between bg-slate-900/60 border border-slate-800/80 p-3 rounded-xl">
                <div className="relative w-full sm:w-80">
                  <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
                  <input
                    type="text"
                    placeholder="Search templates or services..."
                    value={templateSearch}
                    onChange={(e) => setTemplateSearch(e.target.value)}
                    className="w-full bg-slate-800 border border-slate-700 rounded-lg pl-9 pr-3 py-1.5 text-sm text-slate-200 focus:outline-none focus:ring-1 focus:ring-blue-500 placeholder:text-slate-500"
                  />
                </div>

                <div className="flex items-center gap-2 w-full sm:w-auto">
                  <button
                    onClick={() => setTemplateFilter('all')}
                    className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                      templateFilter === 'all' ? 'bg-slate-700 text-white' : 'bg-slate-800 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    All ({allTemplates.length})
                  </button>
                  <button
                    onClick={() => setTemplateFilter('frequent')}
                    className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                      templateFilter === 'frequent' ? 'bg-emerald-800/60 text-emerald-200 border border-emerald-700/50' : 'bg-slate-800 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    Frequent Only ({patterns?.frequent_templates.length || 0})
                  </button>
                  <button
                    onClick={() => setTemplateFilter('rare')}
                    className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                      templateFilter === 'rare' ? 'bg-rose-800/60 text-rose-200 border border-rose-700/50' : 'bg-slate-800 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    Rare Only ({patterns?.rare_templates.length || 0})
                  </button>
                </div>
              </div>

              {/* Templates Table */}
              <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden shadow">
                <table className="w-full text-left text-sm text-slate-300">
                  <thead className="bg-slate-950/70 border-b border-slate-800 text-xs font-semibold uppercase tracking-wider text-slate-400">
                    <tr>
                      <th className="py-3 px-4">Pattern Type</th>
                      <th className="py-3 px-4">Template Signature</th>
                      <th className="py-3 px-4">Service</th>
                      <th className="py-3 px-4">Level</th>
                      <th className="py-3 px-4">Volume</th>
                      <th className="py-3 px-4 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60 font-mono text-xs">
                    {filteredTemplates.map((t, idx) => (
                      <tr key={idx} className="hover:bg-slate-800/30 transition">
                        <td className="py-3 px-4 whitespace-nowrap">
                          {t.isRare ? (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-rose-500/20 text-rose-300 border border-rose-500/30">
                              <AlertCircle className="w-3 h-3" />
                              RARE ({t.count})
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                              <CheckCircle2 className="w-3 h-3" />
                              BASELINE ({t.count})
                            </span>
                          )}
                        </td>
                        <td className="py-3 px-4 max-w-md font-mono text-slate-200 truncate" title={t.template}>
                          {t.template}
                        </td>
                        <td className="py-3 px-4 whitespace-nowrap text-slate-400">
                          {t.dominant_service}
                        </td>
                        <td className="py-3 px-4 whitespace-nowrap">
                          <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                            t.dominant_level === 'ERROR' || t.dominant_level === 'CRITICAL' ? 'bg-rose-500/20 text-rose-400' :
                            t.dominant_level === 'WARN' ? 'bg-amber-500/20 text-amber-400' : 'bg-slate-800 text-slate-300'
                          }`}>
                            {t.dominant_level}
                          </span>
                        </td>
                        <td className="py-3 px-4 whitespace-nowrap">
                          <div className="flex items-center gap-2">
                            <span className="font-semibold text-slate-200">{t.count}</span>
                            <span className="text-[11px] text-slate-500">({t.percentage}%)</span>
                          </div>
                        </td>
                        <td className="py-3 px-4 whitespace-nowrap text-right font-sans">
                          <button
                            onClick={() => handleQuickAddNote(
                              `Investigate Template: ${t.template.slice(0, 50)}...`,
                              `Rare template observed ${t.count} time(s) on service '${t.dominant_service}'. Signature: ${t.template}`
                            )}
                            className="text-xs text-blue-400 hover:text-blue-300 hover:underline"
                          >
                            + Add Note
                          </button>
                        </td>
                      </tr>
                    ))}
                    {filteredTemplates.length === 0 && (
                      <tr>
                        <td colSpan={6} className="py-8 text-center text-slate-500 font-sans">
                          No log templates match the specified criteria.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* TAB 2: INCIDENT CANDIDATES */}
          {activeTab === 'incidents' && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <span className="text-sm text-slate-400">
                  Temporal anomaly correlation grouped by service and attack signatures.
                </span>
                <span className="text-xs bg-slate-800 border border-slate-700 px-2.5 py-1 rounded text-slate-300 font-medium">
                  {incidents.length} Candidates Identified
                </span>
              </div>

              {incidents.length === 0 ? (
                <div className="bg-slate-900 border border-slate-800 rounded-xl p-12 text-center text-slate-400">
                  <CheckCircle2 className="w-10 h-10 mx-auto mb-3 text-emerald-500" />
                  <h4 className="text-base font-semibold text-slate-200">No High-Risk Incident Candidates</h4>
                  <p className="text-xs text-slate-500 mt-1">
                    No repeated burst of anomalous records was detected. Run Anomaly Detection to discover potential incidents.
                  </p>
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {incidents.map((inc) => (
                    <div
                      key={inc.id}
                      className="bg-slate-900 border border-slate-800 hover:border-slate-700 rounded-xl p-5 shadow transition space-y-3"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <div className="flex items-center gap-2">
                            <span className={`px-2 py-0.5 rounded text-[10px] font-bold tracking-wider ${
                              inc.severity === 'CRITICAL' ? 'bg-rose-500/20 text-rose-400 border border-rose-500/30' :
                              inc.severity === 'ERROR' ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30' :
                              'bg-blue-500/20 text-blue-400 border border-blue-500/30'
                            }`}>
                              {inc.severity}
                            </span>
                            <span className="text-xs font-medium text-slate-400">
                              Service: <span className="text-slate-200 font-semibold">{inc.service}</span>
                            </span>
                          </div>
                          <h4 className="text-base font-bold text-white mt-1.5">{inc.title}</h4>
                        </div>

                        <span className="text-xs px-2 py-1 rounded bg-slate-800 border border-slate-700 text-slate-300 font-medium whitespace-nowrap">
                          {inc.event_count} Events
                        </span>
                      </div>

                      <p className="text-xs text-slate-300 bg-slate-950/60 p-3 rounded-lg border border-slate-800/80 leading-relaxed">
                        {inc.trigger_reason}
                      </p>

                      <div className="flex items-center justify-between text-[11px] text-slate-500 pt-1">
                        <div className="flex items-center gap-1.5">
                          <Clock className="w-3.5 h-3.5" />
                          <span>Status: <strong className="text-slate-300">{inc.status}</strong></span>
                        </div>
                        <button
                          onClick={() => handleQuickAddNote(
                            `Incident Investigation: ${inc.title}`,
                            `Triggered for ${inc.service}: ${inc.trigger_reason}. Event count: ${inc.event_count}.`
                          )}
                          className="text-blue-400 hover:text-blue-300 font-medium hover:underline text-xs"
                        >
                          Triage in Notes &rarr;
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* TAB 3: TRIAGE NOTES */}
          {activeTab === 'notes' && (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              {/* Note Creator Form */}
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 h-fit shadow space-y-4">
                <div className="flex items-center gap-2 text-white font-semibold text-sm border-b border-slate-800 pb-3">
                  <Plus className="w-4 h-4 text-blue-400" />
                  <span>Create Investigation Note</span>
                </div>

                <form onSubmit={handleCreateNote} className="space-y-3">
                  <div>
                    <label className="block text-xs font-medium text-slate-400 mb-1">Title</label>
                    <input
                      type="text"
                      placeholder="e.g., Auth failure surge investigation"
                      value={newNoteTitle}
                      onChange={(e) => setNewNoteTitle(e.target.value)}
                      className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-200 focus:outline-none focus:ring-1 focus:ring-blue-500"
                      required
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-slate-400 mb-1">Review Status</label>
                    <select
                      value={newNoteStatus}
                      onChange={(e) => setNewNoteStatus(e.target.value)}
                      className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-200 focus:outline-none focus:ring-1 focus:ring-blue-500"
                    >
                      <option value="INVESTIGATING">INVESTIGATING</option>
                      <option value="CONFIRMED_ANOMALY">CONFIRMED_ANOMALY</option>
                      <option value="BENIGN_FALSE_POSITIVE">BENIGN_FALSE_POSITIVE</option>
                      <option value="RESOLVED">RESOLVED</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-slate-400 mb-1">Findings / Analysis</label>
                    <textarea
                      rows={4}
                      placeholder="Add technical context, root-cause notes, or triage steps..."
                      value={newNoteBody}
                      onChange={(e) => setNewNoteBody(e.target.value)}
                      className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-200 focus:outline-none focus:ring-1 focus:ring-blue-500"
                      required
                    />
                  </div>

                  <button
                    type="submit"
                    disabled={isSubmittingNote}
                    className="w-full bg-blue-600 hover:bg-blue-500 text-white font-medium py-2 rounded-lg text-xs transition shadow"
                  >
                    {isSubmittingNote ? 'Saving Note...' : 'Save Investigation Note'}
                  </button>
                </form>
              </div>

              {/* Existing Notes Feed */}
              <div className="lg:col-span-2 space-y-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
                    Analyst Investigation Log ({notes.length})
                  </span>
                </div>

                {notes.length === 0 ? (
                  <div className="bg-slate-900 border border-slate-800 rounded-xl p-10 text-center text-slate-400">
                    <FileCheck className="w-10 h-10 mx-auto mb-3 text-slate-600" />
                    <h4 className="text-sm font-semibold text-slate-300">No Investigation Notes Yet</h4>
                    <p className="text-xs text-slate-500 mt-1">
                      Use the form on the left or flag templates from the Templates tab to begin logging findings.
                    </p>
                  </div>
                ) : (
                  <div className="space-y-3">
                    {notes.map((n) => (
                      <div
                        key={n.id}
                        className="bg-slate-900 border border-slate-800 rounded-xl p-4 shadow space-y-2 hover:border-slate-700 transition"
                      >
                        <div className="flex items-start justify-between gap-3">
                          <div>
                            <h4 className="text-sm font-bold text-white">{n.title}</h4>
                            <span className="text-[11px] text-slate-400">
                              By <strong className="text-slate-300">{n.author}</strong> • {new Date(n.created_at).toLocaleString()}
                            </span>
                          </div>

                          <div className="flex items-center gap-2">
                            <select
                              value={n.review_status}
                              onChange={(e) => handleUpdateStatus(n.id, e.target.value)}
                              className={`text-[11px] font-bold rounded px-2.5 py-1 border focus:outline-none ${
                                n.review_status === 'CONFIRMED_ANOMALY' ? 'bg-rose-500/20 text-rose-300 border-rose-500/40' :
                                n.review_status === 'BENIGN_FALSE_POSITIVE' ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40' :
                                n.review_status === 'RESOLVED' ? 'bg-indigo-500/20 text-indigo-300 border-indigo-500/40' :
                                'bg-amber-500/20 text-amber-300 border-amber-500/40'
                              }`}
                            >
                              <option value="INVESTIGATING">INVESTIGATING</option>
                              <option value="CONFIRMED_ANOMALY">CONFIRMED_ANOMALY</option>
                              <option value="BENIGN_FALSE_POSITIVE">BENIGN_FALSE_POSITIVE</option>
                              <option value="RESOLVED">RESOLVED</option>
                            </select>

                            <button
                              onClick={() => handleDeleteNote(n.id)}
                              title="Delete Note"
                              className="text-slate-500 hover:text-rose-400 p-1 transition"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </div>

                        <p className="text-xs text-slate-300 whitespace-pre-wrap leading-relaxed bg-slate-950/40 p-3 rounded-lg border border-slate-800/60 font-mono">
                          {n.notes}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};
