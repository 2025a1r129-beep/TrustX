import React, { useCallback, useEffect, useState } from 'react';
import { Download, FileText } from 'lucide-react';
import { api, getErrorMessage } from '../api/client';
import { AppLayout } from '../components/Layout';
import { EmptyState, ErrorState, LoadingState } from '../components/UI';

interface SimilarityPairItem {
  id: string;
  cosine_similarity: number;
  is_exact_duplicate: boolean;
  match_type: string;
  review_a: { id: string; reviewer: string; product: string; rating: number; snippet: string };
  review_b: { id: string; reviewer: string; product: string; rating: number; snippet: string };
}

export const ReportsHistoryPage: React.FC = () => {
  const [pairs, setPairs] = useState<SimilarityPairItem[]>([]);
  const [verdict, setVerdict] = useState('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);

  const loadPairs = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.get<SimilarityPairItem[]>('/api/similarity/pairs?min_cosine=0.75');
      setPairs(res.data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadPairs();
  }, [loadPairs]);

  const handleDownload = async (format: 'csv' | 'json') => {
    setDownloading(true);
    try {
      const res = await api.get(`/api/reports/export?format=${format}&verdict=${verdict}`, {
        responseType: format === 'csv' ? 'blob' : 'json',
      });
      const blob =
        format === 'csv'
          ? (res.data as Blob)
          : new Blob([JSON.stringify(res.data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `trustx_ai_report.${format}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setDownloading(false);
    }
  };

  return (
    <AppLayout
      title="Reports, Similarity Pairs & Export History"
      subtitle="Export formula-injection-safe CSV/JSON audit reports and inspect semantic duplicate evidence"
    >
      <div className="space-y-6">
        <div className="glass-card flex flex-wrap items-center justify-between gap-4 p-5">
          <div className="flex items-center gap-3">
            <FileText className="h-5 w-5 text-indigo-400" />
            <div>
              <h2 className="text-sm font-semibold text-white">Generate Investigation Export</h2>
              <p className="text-xs text-slate-400">
                CSV cells are sanitized against spreadsheet formula injection (`=`, `+`, `-`, `@`).
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={verdict}
              onChange={(e) => setVerdict(e.target.value)}
              className="rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-white"
            >
              <option value="all">All Verdicts</option>
              <option value="suspicious">Suspicious Only</option>
              <option value="inconclusive">Inconclusive Only</option>
              <option value="likely_genuine">Likely Genuine Only</option>
            </select>
            <button
              type="button"
              disabled={downloading}
              onClick={() => handleDownload('csv')}
              className="gradient-accent inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-semibold text-white"
            >
              <Download className="h-3.5 w-3.5" /> Export CSV
            </button>
            <button
              type="button"
              disabled={downloading}
              onClick={() => handleDownload('json')}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 px-4 py-2 text-xs font-semibold text-slate-200 hover:border-indigo-500"
            >
              <Download className="h-3.5 w-3.5" /> Export JSON
            </button>
          </div>
        </div>

        <div className="glass-card p-5">
          <h2 className="mb-4 text-sm font-semibold text-white">
            Stored Semantic Similarity &amp; Near-Duplicate Pairs ({pairs.length})
          </h2>
          {loading ? (
            <LoadingState />
          ) : error ? (
            <ErrorState message={error} onRetry={loadPairs} />
          ) : pairs.length === 0 ? (
            <EmptyState
              title="No high-similarity pairs stored"
              subtitle="No review pairs exceeded the 0.75 cosine similarity threshold."
            />
          ) : (
            <div className="space-y-3">
              {pairs.map((p) => (
                <div key={p.id} className="rounded-xl border border-slate-800 bg-navy-950 p-4 text-xs">
                  <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                    <span className="rounded bg-purple-500/20 px-2 py-0.5 font-semibold text-purple-300">
                      {p.match_type.replace('_', ' ')} • Cosine {(p.cosine_similarity * 100).toFixed(1)}%
                    </span>
                    {p.is_exact_duplicate && (
                      <span className="rounded bg-red-500/20 px-2 py-0.5 text-[11px] font-semibold text-red-300">
                        Exact Normalized Hash Match
                      </span>
                    )}
                  </div>
                  <div className="grid gap-3 md:grid-cols-2">
                    <div className="rounded-lg bg-navy-900 p-3">
                      <div className="font-semibold text-white">
                        {p.review_a.reviewer} on {p.review_a.product} ({p.review_a.rating}★)
                      </div>
                      <p className="mt-1 text-slate-400">&ldquo;{p.review_a.snippet}&rdquo;</p>
                    </div>
                    <div className="rounded-lg bg-navy-900 p-3">
                      <div className="font-semibold text-white">
                        {p.review_b.reviewer} on {p.review_b.product} ({p.review_b.rating}★)
                      </div>
                      <p className="mt-1 text-slate-400">&ldquo;{p.review_b.snippet}&rdquo;</p>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  );
};
