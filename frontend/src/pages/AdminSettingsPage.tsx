import React, { useCallback, useEffect, useState } from 'react';
import { Database, Lock, RefreshCw, Save, Trash2, Users } from 'lucide-react';
import { api, getErrorMessage } from '../api/client';
import { AppLayout } from '../components/Layout';
import { ErrorState, LoadingState } from '../components/UI';
import { useAuth } from '../context/AuthContext';
import type { User } from '../types';

interface AuditEntry {
  id: string;
  action: string;
  resource_type: string;
  resource_id: string;
  ip_address: string;
  status_code: number;
  created_at: string;
}

export const AdminSettingsPage: React.FC = () => {
  const { user } = useAuth();
  const [weights, setWeights] = useState<Record<string, number>>({
    text: 0.25,
    similarity: 0.2,
    behavior: 0.2,
    rating_sentiment_mismatch: 0.1,
    temporal_burst: 0.12,
    network_cluster: 0.13,
  });
  const [users, setUsers] = useState<User[]>([]);
  const [logs, setLogs] = useState<AuditEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const isAdmin = user?.role === 'admin';

  const loadSettings = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const sRes = await api.get<{ signal_weights: Record<string, number> }>('/api/admin/settings');
      setWeights(sRes.data.signal_weights);
      if (isAdmin) {
        const [uRes, lRes] = await Promise.all([
          api.get<User[]>('/api/admin/users'),
          api.get<AuditEntry[]>('/api/admin/audit-logs?limit=40'),
        ]);
        setUsers(uRes.data);
        setLogs(lRes.data);
      }
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [isAdmin]);

  useEffect(() => {
    void loadSettings();
  }, [loadSettings]);

  const handleSaveWeights = async () => {
    setStatusMsg(null);
    try {
      const res = await api.put<{ signal_weights: Record<string, number> }>('/api/admin/settings', weights);
      setWeights(res.data.signal_weights);
      setStatusMsg('Normalized signal weights updated and corpus risk scores recomputed.');
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const handleRoleChange = async (uid: string, role: string, isActive: boolean) => {
    try {
      await api.patch(`/api/admin/users/${uid}`, { role, is_active: isActive });
      await loadSettings();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const handleDemoSeed = async () => {
    try {
      await api.post('/api/demo/seed');
      setStatusMsg('Synthetic demo dataset seeded and intelligence recomputed.');
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const handleDemoClear = async () => {
    try {
      await api.delete('/api/demo/clear');
      setStatusMsg('Synthetic demo records cleared from database.');
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <AppLayout
      title="Admin Settings, RBAC & Security Audit Logs"
      subtitle="Configure Explainable Trust Engine signal weights, user roles, and synthetic demo data"
    >
      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadSettings} />
      ) : (
        <div className="space-y-6">
          {statusMsg && (
            <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/15 px-4 py-2.5 text-xs text-emerald-200">
              {statusMsg}
            </div>
          )}

          {!isAdmin && (
            <div className="flex items-center gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-xs text-amber-200">
              <Lock className="h-4 w-4 shrink-0" />
              Signed in as <strong>{user?.role}</strong>. Weight updates, user role management, and audit logs require
              an <strong>admin</strong> account.
            </div>
          )}

          <div className="grid gap-6 lg:grid-cols-12">
            {/* Signal Weights */}
            <div className="glass-card space-y-4 p-5 lg:col-span-6">
              <h2 className="text-sm font-semibold text-white">Explainable Trust Engine Signal Weights</h2>
              <div className="space-y-3">
                {Object.entries(weights).map(([key, val]) => (
                  <div key={key} className="space-y-1 text-xs">
                    <div className="flex justify-between text-slate-300">
                      <span className="capitalize">{key.replace(/_/g, ' ')}</span>
                      <span className="font-mono">{(val * 100).toFixed(1)}%</span>
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={0.6}
                      step={0.01}
                      disabled={!isAdmin}
                      value={val}
                      onChange={(e) => setWeights((prev) => ({ ...prev, [key]: Number(e.target.value) }))}
                      className="w-full accent-indigo-500"
                    />
                  </div>
                ))}
              </div>
              {isAdmin && (
                <button
                  type="button"
                  onClick={handleSaveWeights}
                  className="gradient-accent inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-semibold text-white"
                >
                  <Save className="h-3.5 w-3.5" /> Save &amp; Recompute Corpus
                </button>
              )}
            </div>

            {/* Demo Data Controls */}
            <div className="glass-card space-y-4 p-5 lg:col-span-6">
              <div className="flex items-center gap-2">
                <Database className="h-4 w-4 text-purple-400" />
                <h2 className="text-sm font-semibold text-white">Synthetic Demo Mode Management</h2>
              </div>
              <p className="text-xs text-slate-400">
                Seed or clear synthetic sample products, coordinated review rings, and burst scenarios. Synthetic
                records are strictly tagged `is_synthetic_demo=true`.
              </p>
              <div className="flex flex-wrap gap-3">
                <button
                  type="button"
                  onClick={handleDemoSeed}
                  className="inline-flex items-center gap-2 rounded-lg bg-purple-600 px-4 py-2 text-xs font-semibold text-white hover:bg-purple-500"
                >
                  <RefreshCw className="h-3.5 w-3.5" /> Seed Synthetic Demo Data
                </button>
                {(isAdmin || user?.role === 'investigator') && (
                  <button
                    type="button"
                    onClick={handleDemoClear}
                    className="inline-flex items-center gap-2 rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-2 text-xs font-semibold text-red-200 hover:bg-red-500/20"
                  >
                    <Trash2 className="h-3.5 w-3.5" /> Clear Demo Records
                  </button>
                )}
              </div>
            </div>
          </div>

          {isAdmin && (
            <>
              {/* RBAC User Management */}
              <div className="glass-card p-5">
                <h2 className="mb-4 flex items-center gap-2 text-sm font-semibold text-white">
                  <Users className="h-4 w-4 text-blue-400" /> RBAC User Directory ({users.length})
                </h2>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-navy-950/60 text-slate-400">
                      <tr>
                        <th className="px-3 py-2">Name</th>
                        <th className="px-3 py-2">Email</th>
                        <th className="px-3 py-2">Role</th>
                        <th className="px-3 py-2">Active</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {users.map((u) => (
                        <tr key={u.id}>
                          <td className="px-3 py-2.5 font-medium text-white">{u.full_name}</td>
                          <td className="px-3 py-2.5 text-slate-300">{u.email}</td>
                          <td className="px-3 py-2.5">
                            <select
                              value={u.role}
                              onChange={(e) => handleRoleChange(u.id, e.target.value, u.is_active)}
                              className="rounded border border-slate-700 bg-navy-950 px-2 py-1 text-xs text-white"
                            >
                              <option value="analyst">analyst</option>
                              <option value="investigator">investigator</option>
                              <option value="admin">admin</option>
                            </select>
                          </td>
                          <td className="px-3 py-2.5">
                            <input
                              type="checkbox"
                              checked={u.is_active}
                              onChange={(e) => handleRoleChange(u.id, u.role, e.target.checked)}
                              className="h-4 w-4 accent-indigo-500"
                            />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Security Audit Logs */}
              <div className="glass-card p-5">
                <h2 className="mb-4 text-sm font-semibold text-white">Immutable Security Audit Logs</h2>
                <div className="max-h-72 overflow-y-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-navy-950/60 text-slate-400">
                      <tr>
                        <th className="px-3 py-2">Timestamp</th>
                        <th className="px-3 py-2">Action</th>
                        <th className="px-3 py-2">Resource</th>
                        <th className="px-3 py-2">Status</th>
                        <th className="px-3 py-2">IP</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {logs.map((l) => (
                        <tr key={l.id}>
                          <td className="px-3 py-2 font-mono text-[11px] text-slate-400">
                            {new Date(l.created_at).toLocaleString()}
                          </td>
                          <td className="px-3 py-2 font-medium text-indigo-300">{l.action}</td>
                          <td className="px-3 py-2 text-slate-300">
                            {l.resource_type} {l.resource_id ? `(${l.resource_id.slice(0, 8)})` : ''}
                          </td>
                          <td className="px-3 py-2 font-mono text-slate-200">{l.status_code}</td>
                          <td className="px-3 py-2 font-mono text-slate-400">{l.ip_address || 'local'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}
        </div>
      )}
    </AppLayout>
  );
};
