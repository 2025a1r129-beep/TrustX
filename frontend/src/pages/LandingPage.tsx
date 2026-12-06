import React from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  Bot,
  Lock,
  Network,
  ShieldAlert,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export const LandingPage: React.FC = () => {
  const { user } = useAuth();

  const features = [
    {
      icon: Activity,
      title: 'Multi-Signal Detection Engine',
      desc: 'Combines calibrated TF-IDF text models, all-MiniLM-L6-v2 semantic similarity, XGBoost behavioral scoring, and VADER rating-sentiment checks.',
    },
    {
      icon: Network,
      title: 'Review Mafia Network Explorer',
      desc: 'Constructs NetworkX reviewer-product-review graphs to surface coordinated clusters and shared phrasing patterns for human review.',
    },
    {
      icon: TrendingUp,
      title: 'Review Burst Intelligence',
      desc: 'Detects statistically documented volume spikes, concentration anomalies, and star-rating shifts across time windows.',
    },
    {
      icon: Sparkles,
      title: 'Explainable Trust Scoring',
      desc: 'Separates suspicious, likely genuine, and inconclusive verdicts with per-signal attribution weights and transparent evidence.',
    },
    {
      icon: Bot,
      title: 'Grounded AI Fraud Investigator',
      desc: 'Synthesizes structured evidence returned strictly by the analysis engine into clear analyst briefings and audit checklists.',
    },
    {
      icon: Lock,
      title: 'Defensive App Security',
      desc: 'Argon2id password hashing, JWT authentication, RBAC access controls, rate limiting, XSS/CSV sanitization, and immutable audit logs.',
    },
  ];

  return (
    <div className="min-h-screen bg-navy-950 text-slate-100">
      <header className="mx-auto flex max-w-7xl items-center justify-between px-6 py-5">
        <div className="flex items-center gap-3">
          <div className="gradient-accent flex h-10 w-10 items-center justify-center rounded-xl shadow-lg shadow-purple-900/40">
            <ShieldAlert className="h-5 w-5 text-white" />
          </div>
          <div>
            <span className="text-base font-bold tracking-wide text-white">TRUSTX AI</span>
            <span className="ml-2 rounded border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 text-[10px] font-semibold uppercase text-indigo-300">
              v1.0
            </span>
          </div>
        </div>
        <div className="flex items-center gap-3">
          {user ? (
            <Link
              to="/dashboard"
              className="gradient-accent inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold text-white shadow-md shadow-indigo-900/40 transition hover:opacity-95"
            >
              Open Dashboard <ArrowRight className="h-4 w-4" />
            </Link>
          ) : (
            <>
              <Link
                to="/auth"
                className="rounded-lg border border-slate-700 px-4 py-2 text-xs font-semibold text-slate-200 transition hover:border-indigo-500/60"
              >
                Sign In
              </Link>
              <Link
                to="/auth?mode=register"
                className="gradient-accent inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold text-white shadow-md shadow-indigo-900/40 transition hover:opacity-95"
              >
                Get Started <ArrowRight className="h-4 w-4" />
              </Link>
            </>
          )}
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-6 pb-20 pt-10">
        <div className="relative overflow-hidden rounded-2xl border border-slate-800/80 bg-gradient-to-br from-navy-900 via-navy-950 to-indigo-950/40 p-8 lg:p-14">
          <div className="max-w-3xl space-y-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-purple-500/30 bg-purple-500/10 px-3 py-1 text-xs font-medium text-purple-300">
              <Sparkles className="h-3.5 w-3.5" /> Explainable Review Fraud &amp; Network Intelligence
            </div>
            <h1 className="text-3xl font-extrabold tracking-tight text-white sm:text-5xl">
              Uncover Coordinated Review Rings With Transparent Evidence.
            </h1>
            <p className="text-sm leading-relaxed text-slate-300 sm:text-base">
              TRUSTX AI evaluates linguistic signals, semantic similarity, reviewer behavioral velocity,
              temporal review bursts, and NetworkX community graphs — surfacing explainable risk assessments
              without relying on black-box claims.
            </p>
            <div className="flex flex-wrap items-center gap-4 pt-2">
              <Link
                to={user ? '/dashboard' : '/auth'}
                className="gradient-accent inline-flex items-center gap-2 rounded-xl px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-purple-900/40 transition hover:scale-[1.01]"
              >
                Launch Investigation Platform <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/auth"
                className="rounded-xl border border-slate-700 bg-navy-900/70 px-6 py-3 text-sm font-semibold text-slate-200 transition hover:border-blue-500/50"
              >
                Explore Synthetic Demo Mode
              </Link>
            </div>
          </div>
        </div>

        <section className="mt-14 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {features.map(({ icon: Icon, title, desc }) => (
            <div
              key={title}
              className="glass-card p-6 transition hover:border-indigo-500/40"
            >
              <div className="mb-4 inline-flex h-10 w-10 items-center justify-center rounded-lg bg-indigo-500/15 text-indigo-300">
                <Icon className="h-5 w-5" />
              </div>
              <h2 className="mb-2 text-base font-semibold text-white">{title}</h2>
              <p className="text-xs leading-relaxed text-slate-400">{desc}</p>
            </div>
          ))}
        </section>
      </main>
    </div>
  );
};
