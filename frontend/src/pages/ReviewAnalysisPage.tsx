import React, { useCallback, useEffect, useState } from 'react';
import { Loader2, Search, Send, Upload } from 'lucide-react';
import { api, getErrorMessage } from '../api/client';
import { AppLayout } from '../components/Layout';
import {
  DemoBadge,
  EmptyState,
  ErrorState,
  LoadingState,
  SignalBars,
  VerdictBadge,
} from '../components/UI';
import { useAuth } from '../context/AuthContext';
import type { ReviewAnalysisResult, ReviewRecord } from '../types';

export const ReviewAnalysisPage: React.FC = () => {
  const { demoOnly } = useAuth();
  const [reviews, setReviews] = useState<ReviewRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState('');
  const [verdictFilter, setVerdictFilter] = useState('all');

  // Quick analyzer state
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [rating, setRating] = useState(5);
  const [freq, setFreq] = useState(0.5);
  const [ageDays, setAgeDays] = useState(120);
  const [analyzing, setAnalyzing] = useState(false);
  const [quickResult, setQuickResult] = useState<ReviewAnalysisResult | null>(null);
  const [analyzeErr, setAnalyzeErr] = useState<string | null>(null);

  // CSV upload state
  const [uploading, setUploading] = useState(false);
  const [uploadMsg, setUploadMsg] = useState<string | null>(null);

  const loadReviews = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (verdictFilter !== 'all') params.set('verdict', verdictFilter);
      if (search.trim()) params.set('search', search.trim());
      if (demoOnly) params.set('demo_only', 'true');
      const res = await api.get<ReviewRecord[]>(`/api/reviews?${params.toString()}`);
      setReviews(res.data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [verdictFilter, search, demoOnly]);

  useEffect(() => {
    void loadReviews();
  }, [loadReviews]);

  const handleQuickAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    setAnalyzing(true);
    setAnalyzeErr(null);
    try {
      const res = await api.post<ReviewAnalysisResult>('/api/analysis/quick', {
        title,
        content,
        rating,
        reviewer_frequency_per_day: freq,
        account_age_days: ageDays,
      });
      setQuickResult(res.data);
    } catch (err) {
      setAnalyzeErr(getErrorMessage(err));
    } finally {
      setAnalyzing(false);
    }
  };

  const handleSaveToDatabase = async () => {
    if (!content.trim()) return;
    setAnalyzing(true);
    setAnalyzeErr(null);
    try {
      const res = await api.post<ReviewAnalysisResult>('/api/reviews/submit', {
        product_external_id: 'MANUAL-PROD-01',
        product_name: 'Submitted Review Product',
        reviewer_external_id: `MANUAL-REV-${Date.now().toString().slice(-5)}`,
        reviewer_name: 'Manual Submission User',
        account_age_days: ageDays,
        rating,
        title,
        content,
        is_synthetic_demo: false,
      });
      setQuickResult(res.data);
      await loadReviews();
    } catch (err) {
      setAnalyzeErr(getErrorMessage(err));
    } finally {
      setAnalyzing(false);
    }
  };

  const handleCsvUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setUploadMsg(null);
    try {
      const formData = new FormData();
      formData.append('file', file);
      const res = await api.post<{ ingested_rows: number; skipped_rows: number; clusters_detected: number }>(
        '/api/reviews/upload-csv',
        formData,
      );
      setUploadMsg(
        `Ingested ${res.data.ingested_rows} review(s), skipped ${res.data.skipped_rows}. Clusters active: ${res.data.clusters_detected}.`,
      );
      await loadReviews();
    } catch (err) {
      setUploadMsg(`Upload error: ${getErrorMessage(err)}`);
    } finally {
      setUploading(false);
      e.target.value = '';
    }
  };

  return (
    <AppLayout
      title="Review Analysis Engine"
      subtitle="Analyze individual reviews, upload CSV batches, and inspect multi-signal explanations"
    >
      <div className="space-y-6">
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Interactive Single Review Analyzer */}
          <form onSubmit={handleQuickAnalyze} className="glass-card space-y-4 p-5 lg:col-span-6">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white">Live Multi-Signal Review Analyzer</h2>
              <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-700 bg-navy-950 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-indigo-500">
                <Upload className="h-3.5 w-3.5 text-indigo-400" />
                {uploading ? 'Uploading...' : 'Upload CSV'}
                <input type="file" accept=".csv" onChange={handleCsvUpload} className="hidden" />
              </label>
            </div>

            {uploadMsg && (
              <div className="rounded-lg border border-indigo-500/30 bg-indigo-500/10 px-3 py-2 text-xs text-indigo-200">
                {uploadMsg}
              </div>
            )}
            {analyzeErr && (
              <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-200">
                {analyzeErr}
              </div>
            )}

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs text-slate-300">Review Title</label>
                <input
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Optional title"
                  className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-white"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-300">Star Rating</label>
                <select
                  value={rating}
                  onChange={(e) => setRating(Number(e.target.value))}
                  className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-white"
                >
                  {[5, 4, 3, 2, 1].map((s) => (
                    <option key={s} value={s}>
                      {s} Star{s > 1 ? 's' : ''}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label className="mb-1 block text-xs text-slate-300">Review Content</label>
              <textarea
                required
                minLength={5}
                rows={4}
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="Paste review text to evaluate linguistic, similarity, sentiment, and behavioral signals..."
                className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-white"
              />
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs text-slate-300">
                  Reviewer Frequency (reviews/day)
                </label>
                <input
                  type="number"
                  step="0.1"
                  min={0}
                  max={500}
                  value={freq}
                  onChange={(e) => setFreq(Number(e.target.value))}
                  className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-white"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-300">Account Age (days)</label>
                <input
                  type="number"
                  min={0}
                  max={10000}
                  value={ageDays}
                  onChange={(e) => setAgeDays(Number(e.target.value))}
                  className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-white"
                />
              </div>
            </div>

            <div className="flex flex-wrap gap-3">
              <button
                type="submit"
                disabled={analyzing}
                className="gradient-accent inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold text-white"
              >
                {analyzing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                Run Explainable Analysis
              </button>
              <button
                type="button"
                disabled={analyzing || content.trim().length < 5}
                onClick={handleSaveToDatabase}
                className="rounded-lg border border-slate-700 px-4 py-2 text-xs font-semibold text-slate-200 hover:border-blue-500/60"
              >
                Submit &amp; Store in DB
              </button>
            </div>
          </form>

          {/* Signal Breakdown Output */}
          <div className="glass-card p-5 lg:col-span-6">
            <h2 className="mb-4 text-sm font-semibold text-white">Explainable Risk Assessment</h2>
            {!quickResult ? (
              <div className="flex h-64 items-center justify-center text-center text-xs text-slate-400">
                Submit text on the left to inspect the 6-signal attribution breakdown, cosine corpus matches, and verdict.
              </div>
            ) : (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-navy-950 p-3.5">
                  <div>
                    <div className="text-[11px] uppercase tracking-wider text-slate-400">
                      Heuristic Composite Risk Index
                    </div>
                    <div className="text-2xl font-bold text-white">
                      {quickResult.composite_risk_score.toFixed(1)}
                      <span className="text-xs font-normal text-slate-400"> / 100</span>
                    </div>
                  </div>
                  <VerdictBadge verdict={quickResult.verdict} />
                </div>

                <SignalBars signals={quickResult.signal_contributions} />

                {quickResult.matched_similar_reviews && quickResult.matched_similar_reviews.length > 0 && (
                  <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs">
                    <div className="mb-1 font-semibold text-amber-200">
                      Similar Corpus Matches (all-MiniLM-L6-v2)
                    </div>
                    {quickResult.matched_similar_reviews.map((m) => (
                      <div key={m.review_id} className="mt-1 text-[11px] text-slate-200">
                        • cos={m.cosine_similarity} ({m.match_type}): &ldquo;{m.snippet}&rdquo;
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Review Corpus Table */}
        <div className="glass-card p-5">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-sm font-semibold text-white">Stored Reviews &amp; Risk Verdicts</h2>
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search reviews, products..."
                  className="rounded-lg border border-slate-700 bg-navy-950 py-1.5 pl-8 pr-3 text-xs text-white"
                />
              </div>
              <select
                value={verdictFilter}
                onChange={(e) => setVerdictFilter(e.target.value)}
                className="rounded-lg border border-slate-700 bg-navy-950 px-3 py-1.5 text-xs text-white"
              >
                <option value="all">All Verdicts</option>
                <option value="suspicious">Suspicious</option>
                <option value="inconclusive">Inconclusive</option>
                <option value="likely_genuine">Likely Genuine</option>
              </select>
            </div>
          </div>

          {loading ? (
            <LoadingState />
          ) : error ? (
            <ErrorState message={error} onRetry={loadReviews} />
          ) : reviews.length === 0 ? (
            <EmptyState title="No matching reviews" subtitle="Adjust search or verdict filters." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-navy-950/60 text-slate-400">
                  <tr>
                    <th className="px-3 py-2.5">Product</th>
                    <th className="px-3 py-2.5">Reviewer</th>
                    <th className="px-3 py-2.5">★</th>
                    <th className="px-3 py-2.5">Verdict</th>
                    <th className="px-3 py-2.5">Risk</th>
                    <th className="px-3 py-2.5">Sim</th>
                    <th className="px-3 py-2.5">Evidence</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {reviews.map((r) => (
                    <tr key={r.id} className="hover:bg-navy-850/60">
                      <td className="px-3 py-3 font-medium text-slate-200">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span>{r.product_name}</span>
                          <DemoBadge isDemo={r.is_synthetic_demo} />
                        </div>
                      </td>
                      <td className="px-3 py-3 text-slate-300">{r.reviewer_name}</td>
                      <td className="px-3 py-3 font-mono text-amber-300">{r.rating}</td>
                      <td className="px-3 py-3">
                        <VerdictBadge verdict={r.verdict} />
                      </td>
                      <td className="px-3 py-3 font-mono font-semibold text-white">
                        {r.composite_risk_score?.toFixed(1) ?? '—'}
                      </td>
                      <td className="px-3 py-3 font-mono text-slate-300">
                        {r.similarity_score !== null ? `${Math.round(r.similarity_score * 100)}%` : '—'}
                      </td>
                      <td className="max-w-md px-3 py-3 text-slate-400">
                        <div className="line-clamp-2">{r.content}</div>
                        {r.evidence_summary?.[0] && (
                          <div className="mt-1 text-[11px] text-indigo-300">{r.evidence_summary[0]}</div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  );
};
