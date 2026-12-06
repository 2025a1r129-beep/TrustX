import React, { useCallback, useEffect, useState } from 'react';
import { BarChart3, CheckCircle2, Cpu } from 'lucide-react';
import {
  Bar,
  BarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, getErrorMessage } from '../api/client';
import { AppLayout } from '../components/Layout';
import { EmptyState, ErrorState, LoadingState } from '../components/UI';
import type { ModelVersionItem } from '../types';

export const TrustAnalyticsPage: React.FC = () => {
  const [models, setModels] = useState<ModelVersionItem[]>([]);
  const [signalAverages, setSignalAverages] = useState<Array<{ signal: string; average: number }>>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [mRes, oRes] = await Promise.all([
        api.get<ModelVersionItem[]>('/api/analytics/models'),
        api.get<{ signal_averages: Array<{ signal: string; average: number }> }>('/api/analytics/overview'),
      ]);
      setModels(mRes.data);
      setSignalAverages(oRes.data.signal_averages);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  return (
    <AppLayout
      title="Trust Score & Model Evaluation Analytics"
      subtitle="Held-out reviewer-aware split metrics, confusion matrices, calibration status, and signal averages"
    >
      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadAnalytics} />
      ) : models.length === 0 ? (
        <EmptyState title="No trained model versions recorded" subtitle="Run scripts/train_models.py to populate metrics." />
      ) : (
        <div className="space-y-6">
          <div className="glass-card p-5">
            <h2 className="mb-4 flex items-center gap-2 text-sm font-semibold text-white">
              <BarChart3 className="h-4 w-4 text-blue-400" /> Corpus-Wide Signal Attribution Averages
            </h2>
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={signalAverages}>
                  <XAxis dataKey="signal" stroke="#94a3b8" fontSize={11} />
                  <YAxis stroke="#94a3b8" fontSize={11} domain={[0, 100]} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0a0f24', borderColor: '#334155', fontSize: '12px' }}
                  />
                  <Bar dataKey="average" fill="#3b82f6" radius={[5, 5, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            {models.map((m) => {
              const cm = m.metrics.confusion_matrix;
              return (
                <div key={m.id} className="glass-card space-y-4 p-5 text-xs">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-bold text-white">{m.model_name}</span>
                        {m.is_active && (
                          <span className="inline-flex items-center gap-1 rounded bg-emerald-500/20 px-2 py-0.5 text-[10px] font-semibold text-emerald-300">
                            <CheckCircle2 className="h-3 w-3" /> Active
                          </span>
                        )}
                      </div>
                      <div className="text-[11px] text-slate-400">
                        {m.algorithm} • Tag: <span className="font-mono">{m.version_tag}</span>
                      </div>
                    </div>
                    <span className="rounded border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 text-[10px] text-indigo-300">
                      {m.is_calibrated ? 'Platt Calibrated' : 'Uncalibrated Score'}
                    </span>
                  </div>

                  <div className="rounded-lg bg-navy-950 p-3 text-[11px] text-slate-300">
                    <div>
                      <strong>Dataset:</strong> {m.dataset_source}
                    </div>
                    <div>
                      <strong>Split Strategy:</strong> {m.split_strategy}
                    </div>
                  </div>

                  <div className="grid grid-cols-4 gap-2">
                    <div className="rounded-lg bg-navy-950 p-2.5 text-center">
                      <div className="text-[10px] text-slate-400">Precision</div>
                      <div className="font-mono text-sm font-bold text-white">
                        {m.metrics.precision ?? '—'}
                      </div>
                    </div>
                    <div className="rounded-lg bg-navy-950 p-2.5 text-center">
                      <div className="text-[10px] text-slate-400">Recall</div>
                      <div className="font-mono text-sm font-bold text-white">
                        {m.metrics.recall ?? '—'}
                      </div>
                    </div>
                    <div className="rounded-lg bg-navy-950 p-2.5 text-center">
                      <div className="text-[10px] text-slate-400">F1 Score</div>
                      <div className="font-mono text-sm font-bold text-indigo-300">
                        {m.metrics.f1_score ?? '—'}
                      </div>
                    </div>
                    <div className="rounded-lg bg-navy-950 p-2.5 text-center">
                      <div className="text-[10px] text-slate-400">ROC-AUC</div>
                      <div className="font-mono text-sm font-bold text-purple-300">
                        {m.metrics.roc_auc ?? '—'}
                      </div>
                    </div>
                  </div>

                  {cm && (
                    <div>
                      <div className="mb-2 text-[11px] font-semibold uppercase text-slate-400">
                        Held-Out Test Confusion Matrix
                      </div>
                      <div className="grid grid-cols-2 gap-2 text-center">
                        <div className="rounded border border-emerald-500/20 bg-emerald-500/10 p-2">
                          <div className="text-[10px] text-emerald-300">True Negative (Genuine)</div>
                          <div className="font-mono text-base font-bold text-white">{cm.tn}</div>
                        </div>
                        <div className="rounded border border-amber-500/20 bg-amber-500/10 p-2">
                          <div className="text-[10px] text-amber-300">False Positive</div>
                          <div className="font-mono text-base font-bold text-white">{cm.fp}</div>
                        </div>
                        <div className="rounded border border-red-500/20 bg-red-500/10 p-2">
                          <div className="text-[10px] text-red-300">False Negative</div>
                          <div className="font-mono text-base font-bold text-white">{cm.fn}</div>
                        </div>
                        <div className="rounded border border-indigo-500/20 bg-indigo-500/10 p-2">
                          <div className="text-[10px] text-indigo-300">True Positive (Suspicious)</div>
                          <div className="font-mono text-base font-bold text-white">{cm.tp}</div>
                        </div>
                      </div>
                    </div>
                  )}

                  {m.metrics.distilbert_evaluation_note && (
                    <div className="flex items-start gap-2 rounded-lg border border-slate-800 bg-navy-950 p-3 text-[11px] text-slate-400">
                      <Cpu className="mt-0.5 h-4 w-4 shrink-0 text-indigo-400" />
                      <span>{m.metrics.distilbert_evaluation_note}</span>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </AppLayout>
  );
};
