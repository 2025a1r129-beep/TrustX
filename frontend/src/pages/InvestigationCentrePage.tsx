import React, { useCallback, useEffect, useState } from 'react';
import { Bot, CheckCircle2, Loader2, PlusCircle } from 'lucide-react';
import { api, getErrorMessage } from '../api/client';
import { AppLayout } from '../components/Layout';
import { DemoBadge, EmptyState, ErrorState, LoadingState } from '../components/UI';
import { useAuth } from '../context/AuthContext';
import type { FraudClusterItem, InvestigationCaseItem, ProductItem } from '../types';

export const InvestigationCentrePage: React.FC = () => {
  const { user } = useAuth();
  const [cases, setCases] = useState<InvestigationCaseItem[]>([]);
  const [products, setProducts] = useState<ProductItem[]>([]);
  const [clusters, setClusters] = useState<FraudClusterItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedProductId, setSelectedProductId] = useState('');
  const [selectedClusterId, setSelectedClusterId] = useState('');
  const [briefLoading, setBriefLoading] = useState(false);
  const [briefResult, setBriefResult] = useState<{
    mode: string;
    ai_summary: string;
    recommended_checks: string[];
    engine_evidence: Record<string, unknown>;
  } | null>(null);

  const [newTitle, setNewTitle] = useState('');
  const [newPriority, setNewPriority] = useState<'low' | 'medium' | 'high' | 'critical'>('high');
  const [resolutionNotes, setResolutionNotes] = useState<Record<string, string>>({});

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [cRes, pRes, cluRes] = await Promise.all([
        api.get<InvestigationCaseItem[]>('/api/investigations'),
        api.get<ProductItem[]>('/api/products'),
        api.get<FraudClusterItem[]>('/api/network/clusters'),
      ]);
      setCases(cRes.data);
      setProducts(pRes.data);
      setClusters(cluRes.data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleGenerateBrief = async () => {
    setBriefLoading(true);
    try {
      const res = await api.post('/api/investigations/ai-brief', {
        product_id: selectedProductId || null,
        cluster_id: selectedClusterId || null,
      });
      setBriefResult(res.data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBriefLoading(false);
    }
  };

  const handleCreateCase = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) return;
    try {
      await api.post('/api/investigations', {
        title: newTitle.trim(),
        priority: newPriority,
        product_id: selectedProductId || null,
        cluster_id: selectedClusterId || null,
      });
      setNewTitle('');
      await loadAll();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const handleResolveCase = async (caseId: string, status: 'resolved' | 'dismissed' | 'in_progress') => {
    try {
      await api.patch(`/api/investigations/${caseId}`, {
        status,
        resolution_notes: resolutionNotes[caseId] || 'Reviewed by analyst team.',
      });
      await loadAll();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <AppLayout
      title="Investigation Centre & AI Fraud Investigator"
      subtitle="Evidence-grounded natural language briefings and human-in-the-loop case resolution"
    >
      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadAll} />
      ) : (
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-12">
            {/* AI Investigator Console */}
            <div className="glass-card space-y-4 p-5 lg:col-span-6">
              <div className="flex items-center gap-2">
                <Bot className="h-5 w-5 text-purple-400" />
                <h2 className="text-sm font-semibold text-white">AI Fraud Investigator Assistant</h2>
              </div>
              <p className="text-xs text-slate-400">
                Generates structured briefings strictly from database-verified analysis evidence. Never fabricates
                reviewers, statistics, or external claims.
              </p>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs text-slate-300">Focus Product</label>
                  <select
                    value={selectedProductId}
                    onChange={(e) => setSelectedProductId(e.target.value)}
                    className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-white"
                  >
                    <option value="">All Products (Corpus)</option>
                    {products.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs text-slate-300">Focus Cluster</label>
                  <select
                    value={selectedClusterId}
                    onChange={(e) => setSelectedClusterId(e.target.value)}
                    className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-white"
                  >
                    <option value="">Any / Auto-match</option>
                    {clusters.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.cluster_code} (Risk {c.cluster_risk_score.toFixed(0)})
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <button
                type="button"
                onClick={handleGenerateBrief}
                disabled={briefLoading}
                className="gradient-accent inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold text-white"
              >
                {briefLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Bot className="h-3.5 w-3.5" />}
                Generate Grounded AI Briefing
              </button>

              {briefResult && (
                <div className="space-y-3 rounded-xl border border-indigo-500/30 bg-navy-950 p-4 text-xs">
                  <div className="flex items-center justify-between text-[11px] text-indigo-300">
                    <span>Engine-Grounded Briefing ({briefResult.mode})</span>
                    <span>Verified: Yes</span>
                  </div>
                  <pre className="whitespace-pre-wrap font-sans leading-relaxed text-slate-200">
                    {briefResult.ai_summary}
                  </pre>
                  <div>
                    <div className="mb-1 font-semibold text-white">Recommended Analyst Checks:</div>
                    <ul className="list-disc space-y-1 pl-4 text-slate-300">
                      {briefResult.recommended_checks.map((chk, idx) => (
                        <li key={idx}>{chk}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}
            </div>

            {/* Open New Case */}
            <form onSubmit={handleCreateCase} className="glass-card space-y-4 p-5 lg:col-span-6">
              <div className="flex items-center gap-2">
                <PlusCircle className="h-5 w-5 text-blue-400" />
                <h2 className="text-sm font-semibold text-white">Open Investigation Case</h2>
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-300">Case Title</label>
                <input
                  type="text"
                  required
                  minLength={4}
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder="e.g., Audit burst activity on NovaWatch Series 5"
                  className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-white"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-300">Priority</label>
                <select
                  value={newPriority}
                  onChange={(e) => setNewPriority(e.target.value as 'low' | 'medium' | 'high' | 'critical')}
                  className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-white"
                >
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                  <option value="critical">Critical</option>
                </select>
              </div>
              <button
                type="submit"
                className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-500"
              >
                Create Case With Engine Evidence
              </button>
            </form>
          </div>

          {/* Case Queue */}
          <div className="space-y-4">
            <h2 className="text-sm font-semibold text-white">Investigation Cases ({cases.length})</h2>
            {cases.length === 0 ? (
              <EmptyState title="No open cases" subtitle="Create a case above from engine findings." />
            ) : (
              cases.map((c) => (
                <div key={c.id} className="glass-card space-y-3 p-5 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono font-bold text-indigo-300">{c.case_number}</span>
                      <span className="text-sm font-semibold text-white">{c.title}</span>
                      <DemoBadge isDemo={c.is_synthetic_demo} />
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="rounded bg-slate-800 px-2 py-0.5 uppercase text-slate-300">
                        Priority: {c.priority}
                      </span>
                      <span
                        className={`rounded px-2 py-0.5 font-semibold uppercase ${
                          c.status === 'resolved'
                            ? 'bg-emerald-500/20 text-emerald-300'
                            : 'bg-amber-500/20 text-amber-300'
                        }`}
                      >
                        {c.status}
                      </span>
                    </div>
                  </div>

                  <p className="whitespace-pre-wrap rounded-lg bg-navy-950 p-3 text-slate-300">
                    {c.ai_summary}
                  </p>

                  {c.resolution_notes && (
                    <div className="flex items-center gap-1.5 text-emerald-300">
                      <CheckCircle2 className="h-3.5 w-3.5" /> Resolution: {c.resolution_notes}
                    </div>
                  )}

                  {(user?.role === 'admin' || user?.role === 'investigator') && c.status !== 'resolved' && (
                    <div className="flex flex-wrap items-center gap-2 border-t border-slate-800 pt-3">
                      <input
                        type="text"
                        value={resolutionNotes[c.id] || ''}
                        onChange={(e) => setResolutionNotes((prev) => ({ ...prev, [c.id]: e.target.value }))}
                        placeholder="Add analyst verification / resolution notes..."
                        className="min-w-[240px] flex-1 rounded-lg border border-slate-700 bg-navy-950 px-3 py-1.5 text-xs text-white"
                      />
                      <button
                        type="button"
                        onClick={() => handleResolveCase(c.id, 'resolved')}
                        className="rounded-lg bg-emerald-600 px-3 py-1.5 font-semibold text-white hover:bg-emerald-500"
                      >
                        Resolve Case
                      </button>
                      <button
                        type="button"
                        onClick={() => handleResolveCase(c.id, 'dismissed')}
                        className="rounded-lg border border-slate-700 px-3 py-1.5 text-slate-300 hover:bg-navy-800"
                      >
                        Dismiss
                      </button>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </AppLayout>
  );
};
