import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowUpRight,
  Bot,
  Network,
  RefreshCw,
  ShieldCheck,
  TrendingUp,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, getErrorMessage } from '../api/client';
import { AppLayout } from '../components/Layout';
import { DemoBadge, EmptyState, ErrorState, LoadingState, VerdictBadge } from '../components/UI';
import { useAuth } from '../context/AuthContext';
import type { ReviewRecord } from '../types';

interface OverviewResponse {
  kpis: {
    total_reviews: number;
    suspicious_reviews: number;
    inconclusive_reviews: number;
    likely_genuine_reviews: number;
    avg_composite_risk: number;
    avg_product_trust: number;
    active_clusters: number;
    burst_alerts: number;
    open_cases: number;
  };
  verdict_distribution: Array<{ name: string; value: number; color: string }>;
  signal_averages: Array<{ signal: string; average: number }>;
}

export const DashboardPage: React.FC = () => {
  const { demoOnly } = useAuth();
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [recentReviews, setRecentReviews] = useState<ReviewRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [seeding, setSeeding] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const q = demoOnly ? '?demo_only=true' : '';
      const [ovRes, revRes] = await Promise.all([
        api.get<OverviewResponse>(`/api/analytics/overview${q}`),
        api.get<ReviewRecord[]>(`/api/reviews${q ? q + '&' : '?'}limit=8`),
      ]);
      setOverview(ovRes.data);
      setRecentReviews(revRes.data);
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to load dashboard intelligence'));
    } finally {
      setLoading(false);
    }
  }, [demoOnly]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleSeedDemo = async () => {
    setSeeding(true);
    try {
      await api.post('/api/demo/seed');
      await loadData();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSeeding(false);
    }
  };

  return (
    <AppLayout
      title="Trust & Fraud Command Center"
      subtitle="Multi-signal review risk monitoring, network clusters, and temporal burst alerts"
    >
      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadData} />
      ) : !overview || overview.kpis.total_reviews === 0 ? (
        <div className="space-y-4">
          <EmptyState
            title="No reviews ingested yet"
            subtitle="Load the clearly labelled synthetic demo dataset or upload a CSV in Review Analysis to begin."
          />
          <div className="flex justify-center">
            <button
              type="button"
              onClick={handleSeedDemo}
              disabled={seeding}
              className="gradient-accent rounded-lg px-5 py-2.5 text-xs font-semibold text-white"
            >
              {seeding ? 'Seeding Synthetic Demo...' : 'Load Synthetic Demo Dataset'}
            </button>
          </div>
        </div>
      ) : (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-purple-500/30 bg-purple-500/10 px-4 py-2.5 text-xs text-purple-200">
            <span>
              Notice: Synthetic demo records are tagged{' '}
              <strong className="font-semibold">Synthetic Demo</strong> and never represent verified real-world fraud.
            </span>
            <button
              type="button"
              onClick={loadData}
              className="inline-flex items-center gap-1.5 rounded-md bg-navy-900 px-3 py-1 text-xs font-medium text-slate-200 hover:bg-navy-800"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Refresh
            </button>
          </div>

          {/* KPI Grid */}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
            <div className="glass-card p-4">
              <div className="text-xs text-slate-400">Analyzed Reviews</div>
              <div className="mt-1 text-2xl font-bold text-white">{overview.kpis.total_reviews}</div>
              <div className="mt-1 text-[11px] text-slate-400">
                Mean risk index: {overview.kpis.avg_composite_risk}/100
              </div>
            </div>

            <div className="glass-card border-red-500/20 p-4">
              <div className="flex items-center justify-between text-xs text-red-300">
                <span>Suspicious Patterns</span>
                <AlertTriangle className="h-4 w-4" />
              </div>
              <div className="mt-1 text-2xl font-bold text-white">{overview.kpis.suspicious_reviews}</div>
              <div className="mt-1 text-[11px] text-slate-400">
                {overview.kpis.inconclusive_reviews} inconclusive
              </div>
            </div>

            <div className="glass-card border-emerald-500/20 p-4">
              <div className="flex items-center justify-between text-xs text-emerald-300">
                <span>Avg Product Trust</span>
                <ShieldCheck className="h-4 w-4" />
              </div>
              <div className="mt-1 text-2xl font-bold text-white">{overview.kpis.avg_product_trust}</div>
              <div className="mt-1 text-[11px] text-slate-400">Scale 0–100 (higher = safer)</div>
            </div>

            <div className="glass-card border-purple-500/20 p-4">
              <div className="flex items-center justify-between text-xs text-purple-300">
                <span>Review Mafia Clusters</span>
                <Network className="h-4 w-4" />
              </div>
              <div className="mt-1 text-2xl font-bold text-white">{overview.kpis.active_clusters}</div>
              <Link to="/network" className="mt-1 inline-flex items-center gap-1 text-[11px] text-purple-300 hover:underline">
                Explore Graph <ArrowUpRight className="h-3 w-3" />
              </Link>
            </div>

            <div className="glass-card border-blue-500/20 p-4">
              <div className="flex items-center justify-between text-xs text-blue-300">
                <span>Burst &amp; Open Cases</span>
                <TrendingUp className="h-4 w-4" />
              </div>
              <div className="mt-1 text-2xl font-bold text-white">
                {overview.kpis.burst_alerts} / {overview.kpis.open_cases}
              </div>
              <Link to="/investigations" className="mt-1 inline-flex items-center gap-1 text-[11px] text-blue-300 hover:underline">
                Open AI Investigator <Bot className="h-3 w-3" />
              </Link>
            </div>
          </div>

          {/* Charts */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="glass-card p-5">
              <h2 className="mb-4 text-sm font-semibold text-white">Verdict Distribution</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={overview.verdict_distribution}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={55}
                      outerRadius={88}
                      paddingAngle={4}
                    >
                      {overview.verdict_distribution.map((entry) => (
                        <Cell key={entry.name} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{ backgroundColor: '#0a0f24', borderColor: '#334155', fontSize: '12px' }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="flex justify-center gap-4 text-xs">
                {overview.verdict_distribution.map((v) => (
                  <span key={v.name} className="flex items-center gap-1.5 text-slate-300">
                    <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: v.color }} />
                    {v.name}: {v.value}
                  </span>
                ))}
              </div>
            </div>

            <div className="glass-card p-5">
              <h2 className="mb-4 text-sm font-semibold text-white">Average Signal Intensity (0–100)</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={overview.signal_averages}>
                    <XAxis dataKey="signal" stroke="#94a3b8" fontSize={11} />
                    <YAxis stroke="#94a3b8" fontSize={11} domain={[0, 100]} />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#0a0f24', borderColor: '#334155', fontSize: '12px' }}
                    />
                    <Bar dataKey="average" fill="#6366f1" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Recent Reviews */}
          <div className="glass-card overflow-hidden">
            <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
              <h2 className="text-sm font-semibold text-white">Recent Evaluated Reviews</h2>
              <Link to="/reviews" className="text-xs font-medium text-indigo-400 hover:underline">
                View all &amp; analyze →
              </Link>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-navy-950/60 text-slate-400">
                  <tr>
                    <th className="px-4 py-3">Product</th>
                    <th className="px-4 py-3">Reviewer</th>
                    <th className="px-4 py-3">Rating</th>
                    <th className="px-4 py-3">Verdict</th>
                    <th className="px-4 py-3">Risk Index</th>
                    <th className="px-4 py-3">Excerpt</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {recentReviews.map((r) => (
                    <tr key={r.id} className="hover:bg-navy-850/60">
                      <td className="px-4 py-3 font-medium text-slate-200">
                        <div className="flex items-center gap-2">
                          <span>{r.product_name}</span>
                          <DemoBadge isDemo={r.is_synthetic_demo} />
                        </div>
                      </td>
                      <td className="px-4 py-3 text-slate-300">{r.reviewer_name}</td>
                      <td className="px-4 py-3 font-mono text-amber-300">{r.rating}★</td>
                      <td className="px-4 py-3">
                        <VerdictBadge verdict={r.verdict} />
                      </td>
                      <td className="px-4 py-3 font-mono font-semibold text-slate-200">
                        {r.composite_risk_score?.toFixed(1) ?? '—'}
                      </td>
                      <td className="max-w-xs truncate px-4 py-3 text-slate-400">{r.content}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </AppLayout>
  );
};
