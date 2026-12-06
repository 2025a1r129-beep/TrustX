import React, { useCallback, useEffect, useState } from 'react';
import { AlertCircle, Search, ShieldCheck, TrendingUp } from 'lucide-react';
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, getErrorMessage } from '../api/client';
import { AppLayout } from '../components/Layout';
import { DemoBadge, EmptyState, ErrorState, LoadingState, VerdictBadge } from '../components/UI';
import { useAuth } from '../context/AuthContext';
import type { ProductItem } from '../types';

interface ProductDetailPayload {
  product: ProductItem;
  rating_distribution: Array<{ rating: string; count: number }>;
  burst_timeline: Array<{
    date: string;
    review_count: number;
    avg_rating: number;
    z_score: number;
    burst_score: number;
    is_anomaly: boolean;
  }>;
  detected_burst_windows: Array<{ date: string; review_count: number; z_score: number; reasons: string[] }>;
  reviews: Array<{
    id: string;
    reviewer_name: string;
    rating: number;
    content: string;
    verdict: string;
    composite_risk_score: number;
    rating_sentiment_mismatch: number;
  }>;
}

export const ProductIntelligencePage: React.FC = () => {
  const { demoOnly } = useAuth();
  const [products, setProducts] = useState<ProductItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<ProductDetailPayload | null>(null);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadProducts = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (demoOnly) params.set('demo_only', 'true');
      if (search.trim()) params.set('search', search.trim());
      const res = await api.get<ProductItem[]>(`/api/products?${params.toString()}`);
      setProducts(res.data);
      if (res.data.length > 0 && (!selectedId || !res.data.some((p) => p.id === selectedId))) {
        setSelectedId(res.data[0].id);
      }
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [demoOnly, search, selectedId]);

  useEffect(() => {
    void loadProducts();
  }, [loadProducts]);

  useEffect(() => {
    if (!selectedId) {
      setDetail(null);
      return;
    }
    void (async () => {
      try {
        const res = await api.get<ProductDetailPayload>(`/api/products/${selectedId}`);
        setDetail(res.data);
      } catch (err) {
        setError(getErrorMessage(err));
      }
    })();
  }, [selectedId]);

  return (
    <AppLayout
      title="Product Intelligence & Burst Timeline"
      subtitle="Product-level trust scores, temporal volume spikes, and rating-sentiment anomalies"
    >
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="relative w-full max-w-sm">
            <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Filter products or categories..."
              className="w-full rounded-lg border border-slate-700 bg-navy-900 py-2 pl-9 pr-3 text-xs text-white"
            />
          </div>
        </div>

        {loading ? (
          <LoadingState />
        ) : error ? (
          <ErrorState message={error} onRetry={loadProducts} />
        ) : products.length === 0 ? (
          <EmptyState title="No products found" subtitle="Ingest or seed demo reviews to inspect product trust." />
        ) : (
          <div className="grid gap-6 lg:grid-cols-12">
            {/* Product Cards List */}
            <div className="space-y-3 lg:col-span-4">
              {products.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => setSelectedId(p.id)}
                  className={`glass-card w-full p-4 text-left transition ${
                    selectedId === p.id ? 'border-indigo-500 ring-1 ring-indigo-500/40' : 'hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-sm font-semibold text-white">{p.name}</span>
                        <DemoBadge isDemo={p.is_synthetic_demo} />
                      </div>
                      <div className="text-[11px] text-slate-400">
                        {p.category} • {p.review_count} reviews • {p.average_rating}★
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-lg font-bold text-white">{p.trust_score.toFixed(0)}</div>
                      <div className="text-[10px] uppercase text-slate-400">Trust</div>
                    </div>
                  </div>
                  <div className="mt-2 flex items-center justify-between text-[11px]">
                    <span
                      className={`rounded px-2 py-0.5 font-semibold ${
                        p.burst_status === 'burst_detected'
                          ? 'bg-red-500/20 text-red-300'
                          : p.burst_status === 'elevated'
                          ? 'bg-amber-500/20 text-amber-300'
                          : 'bg-emerald-500/15 text-emerald-300'
                      }`}
                    >
                      Burst: {p.burst_status.replace('_', ' ')}
                    </span>
                    <span className="text-slate-400">{p.suspicious_count} suspicious</span>
                  </div>
                </button>
              ))}
            </div>

            {/* Product Detail & Interactive Burst Chart */}
            <div className="space-y-6 lg:col-span-8">
              {detail && (
                <>
                  <div className="glass-card p-5">
                    <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <h2 className="flex items-center gap-2 text-base font-bold text-white">
                          <TrendingUp className="h-4 w-4 text-indigo-400" />
                          Review Burst Intelligence — {detail.product.name}
                        </h2>
                        <p className="text-xs text-slate-400">
                          Flags windows where review volume z-score &ge; 2.0 or window concentration &ge; 45% (min 4 reviews).
                        </p>
                      </div>
                      <div className="flex items-center gap-2 rounded-lg bg-navy-950 px-3 py-1.5 text-xs">
                        <ShieldCheck className="h-4 w-4 text-emerald-400" />
                        <span>Trust Score:</span>
                        <strong className="text-white">{detail.product.trust_score}/100</strong>
                      </div>
                    </div>

                    <div className="h-64">
                      <ResponsiveContainer width="100%" height="100%">
                        <ComposedChart data={detail.burst_timeline}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                          <XAxis dataKey="date" stroke="#94a3b8" fontSize={11} />
                          <YAxis yAxisId="left" stroke="#94a3b8" fontSize={11} />
                          <YAxis yAxisId="right" orientation="right" stroke="#a78bfa" fontSize={11} domain={[0, 1]} />
                          <Tooltip
                            contentStyle={{ backgroundColor: '#0a0f24', borderColor: '#334155', fontSize: '12px' }}
                          />
                          <Area
                            yAxisId="left"
                            type="monotone"
                            dataKey="review_count"
                            name="Reviews / Day"
                            fill="#3b82f6"
                            fillOpacity={0.22}
                            stroke="#3b82f6"
                          />
                          <Line
                            yAxisId="right"
                            type="monotone"
                            dataKey="burst_score"
                            name="Burst Score (0-1)"
                            stroke="#a855f7"
                            strokeWidth={2}
                          />
                        </ComposedChart>
                      </ResponsiveContainer>
                    </div>

                    {detail.detected_burst_windows.length > 0 && (
                      <div className="mt-4 space-y-2 rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs">
                        <div className="flex items-center gap-1.5 font-semibold text-red-200">
                          <AlertCircle className="h-4 w-4" /> Anomaly Burst Windows Detected
                        </div>
                        {detail.detected_burst_windows.map((w) => (
                          <div key={w.date} className="text-slate-200">
                            <strong>{w.date}</strong>: {w.review_count} reviews (z={w.z_score}) — {w.reasons.join('; ')}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  <div className="grid gap-6 md:grid-cols-2">
                    <div className="glass-card p-5">
                      <h3 className="mb-3 text-sm font-semibold text-white">Star Rating Distribution</h3>
                      <div className="h-48">
                        <ResponsiveContainer width="100%" height="100%">
                          <BarChart data={detail.rating_distribution}>
                            <XAxis dataKey="rating" stroke="#94a3b8" fontSize={11} />
                            <YAxis stroke="#94a3b8" fontSize={11} allowDecimals={false} />
                            <Tooltip
                              contentStyle={{ backgroundColor: '#0a0f24', borderColor: '#334155', fontSize: '12px' }}
                            />
                            <Bar dataKey="count" fill="#7c3aed" radius={[5, 5, 0, 0]} />
                          </BarChart>
                        </ResponsiveContainer>
                      </div>
                    </div>

                    <div className="glass-card p-5">
                      <h3 className="mb-3 text-sm font-semibold text-white">Product Review Breakdown</h3>
                      <div className="max-h-48 space-y-2 overflow-y-auto pr-1 text-xs">
                        {detail.reviews.map((r) => (
                          <div key={r.id} className="rounded-lg bg-navy-950 p-2.5">
                            <div className="flex items-center justify-between">
                              <span className="font-medium text-white">{r.reviewer_name} ({r.rating}★)</span>
                              <VerdictBadge verdict={r.verdict} />
                            </div>
                            <p className="mt-1 line-clamp-2 text-slate-400">{r.content}</p>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                </>
              )}
            </div>
          </div>
        )}
      </div>
    </AppLayout>
  );
};
