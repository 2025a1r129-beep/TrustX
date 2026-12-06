import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { KeyRound, Loader2, ShieldAlert, UserPlus } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { getErrorMessage } from '../api/client';

export const AuthPage: React.FC = () => {
  const [params] = useSearchParams();
  const [mode, setMode] = useState<'login' | 'register'>(
    params.get('mode') === 'register' ? 'register' : 'login',
  );
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState<'analyst' | 'investigator'>('analyst');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const { login, register } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === 'login') {
        await login(email, password);
      } else {
        await register(email, fullName, password, role);
      }
      navigate('/dashboard');
    } catch (err) {
      setError(getErrorMessage(err, 'Authentication failed'));
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = (demoEmail: string, demoPwd: string) => {
    setMode('login');
    setEmail(demoEmail);
    setPassword(demoPwd);
    setError(null);
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-navy-950 px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <Link to="/" className="inline-flex items-center gap-2.5">
            <div className="gradient-accent flex h-10 w-10 items-center justify-center rounded-xl">
              <ShieldAlert className="h-5 w-5 text-white" />
            </div>
            <span className="text-xl font-bold text-white">TRUSTX AI</span>
          </Link>
          <p className="mt-2 text-xs text-slate-400">
            Secure Analyst &amp; Fraud Investigation Workspace
          </p>
        </div>

        <div className="glass-card p-6">
          <div className="mb-6 grid grid-cols-2 gap-2 rounded-lg bg-navy-950 p-1">
            <button
              type="button"
              onClick={() => setMode('login')}
              className={`rounded-md py-2 text-xs font-semibold transition ${
                mode === 'login' ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-white'
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => setMode('register')}
              className={`rounded-md py-2 text-xs font-semibold transition ${
                mode === 'register' ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-white'
              }`}
            >
              Register
            </button>
          </div>

          {error && (
            <div className="mb-4 rounded-lg border border-red-500/40 bg-red-500/15 px-3 py-2 text-xs text-red-200">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === 'register' && (
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-300">Full Name</label>
                <input
                  type="text"
                  required
                  minLength={2}
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Maya Chen"
                  className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
                />
              </div>
            )}

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">Work Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="analyst@trustx.ai"
                className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-300">Password</label>
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
              />
              {mode === 'register' && (
                <p className="mt-1 text-[11px] text-slate-400">
                  Minimum 8 characters with letters and numbers.
                </p>
              )}
            </div>

            {mode === 'register' && (
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-300">Role</label>
                <select
                  value={role}
                  onChange={(e) => setRole(e.target.value as 'analyst' | 'investigator')}
                  className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
                >
                  <option value="analyst">Analyst (Read &amp; Submit)</option>
                  <option value="investigator">Investigator (Case Resolution)</option>
                </select>
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="gradient-accent flex w-full items-center justify-center gap-2 rounded-lg py-2.5 text-xs font-semibold text-white shadow-md transition hover:opacity-95 disabled:opacity-60"
            >
              {submitting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : mode === 'login' ? (
                <>
                  <KeyRound className="h-4 w-4" /> Sign In
                </>
              ) : (
                <>
                  <UserPlus className="h-4 w-4" /> Create Account
                </>
              )}
            </button>
          </form>

          <div className="mt-6 border-t border-slate-800 pt-4">
            <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-purple-300">
              Synthetic Demo Mode Accounts
            </div>
            <div className="grid gap-2 sm:grid-cols-2">
              <button
                type="button"
                onClick={() => fillDemo('admin@trustx.ai', 'TrustXAdmin#2026')}
                className="rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-left text-[11px] text-slate-300 transition hover:border-purple-500/50"
              >
                <div className="font-semibold text-white">Demo Admin</div>
                <div className="text-slate-400">Full RBAC &amp; Audit</div>
              </button>
              <button
                type="button"
                onClick={() => fillDemo('investigator@trustx.ai', 'TrustXInv#2026')}
                className="rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-left text-[11px] text-slate-300 transition hover:border-blue-500/50"
              >
                <div className="font-semibold text-white">Demo Investigator</div>
                <div className="text-slate-400">Cases &amp; Network</div>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
