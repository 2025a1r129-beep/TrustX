import React from 'react';
import { AlertTriangle, CheckCircle2, HelpCircle, Inbox, Loader2 } from 'lucide-react';
import type { SignalContribution } from '../types';

export const VerdictBadge: React.FC<{ verdict?: string | null }> = ({ verdict }) => {
  if (verdict === 'suspicious') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-red-500/30 bg-red-500/15 px-2.5 py-0.5 text-xs font-semibold text-red-300">
        <AlertTriangle className="h-3 w-3" /> Suspicious
      </span>
    );
  }
  if (verdict === 'likely_genuine') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/15 px-2.5 py-0.5 text-xs font-semibold text-emerald-300">
        <CheckCircle2 className="h-3 w-3" /> Likely Genuine
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/30 bg-amber-500/15 px-2.5 py-0.5 text-xs font-semibold text-amber-300">
      <HelpCircle className="h-3 w-3" /> Inconclusive
    </span>
  );
};

export const DemoBadge: React.FC<{ isDemo?: boolean }> = ({ isDemo }) =>
  isDemo ? (
    <span className="inline-flex items-center rounded border border-purple-500/40 bg-purple-500/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-purple-300">
      Synthetic Demo
    </span>
  ) : null;

export const LoadingState: React.FC<{ message?: string }> = ({ message = 'Loading intelligence data...' }) => (
  <div className="glass-card flex flex-col items-center justify-center gap-3 p-12 text-slate-400">
    <Loader2 className="h-7 w-7 animate-spin text-accent-purple" />
    <p className="text-sm">{message}</p>
  </div>
);

export const ErrorState: React.FC<{ message: string; onRetry?: () => void }> = ({ message, onRetry }) => (
  <div className="glass-card flex flex-col items-center justify-center gap-3 border-red-500/30 p-8 text-center">
    <AlertTriangle className="h-7 w-7 text-red-400" />
    <p className="text-sm text-red-200">{message}</p>
    {onRetry && (
      <button
        type="button"
        onClick={onRetry}
        className="rounded-lg bg-red-500/20 px-4 py-1.5 text-xs font-medium text-red-200 transition hover:bg-red-500/30"
      >
        Retry
      </button>
    )}
  </div>
);

export const EmptyState: React.FC<{ title: string; subtitle: string }> = ({ title, subtitle }) => (
  <div className="glass-card flex flex-col items-center justify-center gap-2 p-10 text-center text-slate-400">
    <Inbox className="h-8 w-8 text-slate-500" />
    <h3 className="text-sm font-semibold text-slate-200">{title}</h3>
    <p className="max-w-md text-xs text-slate-400">{subtitle}</p>
  </div>
);

export const SignalBars: React.FC<{ signals: SignalContribution[] }> = ({ signals }) => (
  <div className="space-y-3">
    {signals.map((s) => {
      const pct = Math.round(s.raw_score * 100);
      const barColor =
        pct >= 65 ? 'bg-red-500' : pct >= 35 ? 'bg-amber-400' : 'bg-emerald-400';
      return (
        <div key={s.signal} className="space-y-1">
          <div className="flex items-center justify-between text-xs">
            <span className="font-medium capitalize text-slate-200">
              {s.signal.replace(/_/g, ' ')}{' '}
              <span className="text-[10px] text-slate-500">
                (w={Math.round(s.weight * 100)}%
                {s.calibrated ? ' • calibrated' : ''})
              </span>
            </span>
            <span className="font-mono text-slate-300">
              {pct}% (+{s.weighted_contribution.toFixed(1)} pts)
            </span>
          </div>
          <div className="h-2 w-full overflow-hidden rounded-full bg-navy-800">
            <div className={`h-full rounded-full transition-all duration-300 ${barColor}`} style={{ width: `${pct}%` }} />
          </div>
          <p className="text-[11px] text-slate-400">{s.explanation}</p>
        </div>
      );
    })}
  </div>
);
