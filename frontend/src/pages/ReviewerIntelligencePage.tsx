import React, { useCallback, useEffect, useState } from 'react';
import { Search, UserCheck } from 'lucide-react';
import { api, getErrorMessage } from '../api/client';
import { AppLayout } from '../components/Layout';
import { DemoBadge, EmptyState, ErrorState, LoadingState, VerdictBadge } from '../components/UI';
import { useAuth } from '../context/AuthContext';
import type { ReviewerItem } from '../types';

interface ReviewerDetailPayload {
  reviewer: ReviewerItem;
  behavior_metrics: ReviewerItem['behavior_metrics'] & {
    avg_review_length: number;
    length_variance: number;
  };
  reviews: Array<{
    id: string;
    product_name: string;
    rating: number;
    content: string;
    review_timestamp: string;
    verdict: string;
    composite_risk_score: number;
  }>;
}

export const ReviewerIntelligencePage: React.FC = () => {
  const { demoOnly } = useAuth();
  const [reviewers, setReviewers] = useState<ReviewerItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<ReviewerDetailPayload | null>(null);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadReviewers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (demoOnly) params.set('demo_only', 'true');
      if (search.trim()) params.set('search', search.trim());
      const res = await api.get<ReviewerItem[]>(`/api/reviewers?${params.toString()}`);
      setReviewers(res.data);
      if (res.data.length > 0 && (!selectedId || !res.data.some((r) => r.id === selectedId))) {
        setSelectedId(res.data[0].id);
      }
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [demoOnly, search, selectedId]);

  useEffect(() => {
    void loadReviewers();
  }, [loadReviewers]);

  useEffect(() => {
    if (!selectedId) return;
    void (async () => {
      try {
        const res = await api.get<ReviewerDetailPayload>(`/api/reviewers/${selectedId}`);
        setDetail(res.data);
      } catch (err) {
        setError(getErrorMessage(err));
      }
    })();
  }, [selectedId]);

  return (
    <AppLayout
      title="Reviewer Behavioral Intelligence"
      subtitle="XGBoost behavioral risk profiling, posting velocity, rating entropy, and duplicate ratios"
    >
      <div className="space-y-6">
        <div className="relative max-w-sm">
          <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search reviewer name..."
            className="w-full rounded-lg border border-slate-700 bg-navy-900 py-2 pl-9 pr-3 text-xs text-white"
          />
        </div>

        {loading ? (
          <LoadingState />
        ) : error ? (
          <ErrorState message={error} onRetry={loadReviewers} />
        ) : reviewers.length === 0 ? (
          <EmptyState title="No reviewers available" subtitle="Ingest reviews to inspect behavioral signals." />
        ) : (
          <div className="grid gap-6 lg:grid-cols-12">
            <div className="space-y-3 lg:col-span-5">
              {reviewers.map((rev) => (
                <button
                  key={rev.id}
                  type="button"
                  onClick={() => setSelectedId(rev.id)}
                  className={`glass-card w-full p-4 text-left transition ${
                    selectedId === rev.id ? 'border-purple-500 ring-1 ring-purple-500/40' : 'hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <div>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-sm font-semibold text-white">{rev.display_name}</span>
                        <DemoBadge isDemo={rev.is_synthetic_demo} />
                      </div>
                      <div className="text-[11px] text-slate-400">
                        Account age: {rev.account_age_days}d • {rev.total_reviews} reviews • Avg {rev.average_rating}★
                      </div>
                    </div>
                    <div className="text-right">
                      <div
                        className={`font-mono text-base font-bold ${
                          rev.risk_indicator >= 65
                            ? 'text-red-400'
                            : rev.risk_indicator >= 35
                            ? 'text-amber-300'
                            : 'text-emerald-400'
                        }`}
                      >
                        {rev.risk_indicator.toFixed(0)}
                      </div>
                      <div className="text-[10px] uppercase text-slate-400">Behavior Risk</div>
                    </div>
                  </div>
                  {rev.behavior_metrics.anomaly_flags.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {rev.behavior_metrics.anomaly_flags.map((flag) => (
                        <span
                          key={flag}
                          className="rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[10px] text-amber-300"
                        >
                          {flag.replace(/_/g, ' ')}
                        </span>
                      ))}
                    </div>
                  )}
                </button>
              ))}
            </div>

            <div className="space-y-6 lg:col-span-7">
              {detail && (
                <div className="glass-card space-y-5 p-5">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <UserCheck className="h-5 w-5 text-purple-400" />
                      <h2 className="text-base font-bold text-white">{detail.reviewer.display_name}</h2>
                    </div>
                    <span className="font-mono text-xs text-indigo-300">
                      XGBoost Score: {(detail.behavior_metrics.xgboost_behavior_score * 100).toFixed(1)}%
                    </span>
                  </div>

                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <div className="rounded-lg bg-navy-950 p-3">
                      <div className="text-[10px] text-slate-400">Velocity / Day</div>
                      <div className="mt-1 font-mono text-sm font-bold text-white">
                        {detail.behavior_metrics.review_frequency_per_day}
                      </div>
                    </div>
                    <div className="rounded-lg bg-navy-950 p-3">
                      <div className="text-[10px] text-slate-400">Rating Entropy</div>
                      <div className="mt-1 font-mono text-sm font-bold text-white">
                        {detail.behavior_metrics.rating_entropy}
                      </div>
                    </div>
                    <div className="rounded-lg bg-navy-950 p-3">
                      <div className="text-[10px] text-slate-400">Duplicate Ratio</div>
                      <div className="mt-1 font-mono text-sm font-bold text-white">
                        {Math.round(detail.behavior_metrics.duplicate_ratio * 100)}%
                      </div>
                    </div>
                    <div className="rounded-lg bg-navy-950 p-3">
                      <div className="text-[10px] text-slate-400">Min Interval</div>
                      <div className="mt-1 font-mono text-sm font-bold text-white">
                        {detail.behavior_metrics.min_inter_review_minutes.toFixed(1)}m
                      </div>
                    </div>
                  </div>

                  <div>
                    <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
                      Reviewer Activity History
                    </h3>
                    <div className="space-y-2.5">
                      {detail.reviews.map((r) => (
                        <div key={r.id} className="rounded-lg border border-slate-800 bg-navy-950 p-3 text-xs">
                          <div className="flex items-center justify-between">
                            <span className="font-semibold text-white">
                              {r.product_name} • {r.rating}★
                            </span>
                            <VerdictBadge verdict={r.verdict} />
                          </div>
                          <p className="mt-1.5 text-slate-300">{r.content}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </AppLayout>
  );
};
