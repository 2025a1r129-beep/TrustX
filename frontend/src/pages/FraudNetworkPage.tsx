import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Network, ShieldAlert, ZoomIn, ZoomOut } from 'lucide-react';
import { api, getErrorMessage } from '../api/client';
import { AppLayout } from '../components/Layout';
import { DemoBadge, EmptyState, ErrorState, LoadingState } from '../components/UI';
import { useAuth } from '../context/AuthContext';
import type { FraudClusterItem, NetworkGraphPayload } from '../types';

export const FraudNetworkPage: React.FC = () => {
  const { demoOnly, user } = useAuth();
  const [graph, setGraph] = useState<NetworkGraphPayload | null>(null);
  const [clusters, setClusters] = useState<FraudClusterItem[]>([]);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [zoom, setZoom] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadNetwork = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const q = demoOnly ? '?demo_only=true' : '';
      const [gRes, cRes] = await Promise.all([
        api.get<NetworkGraphPayload>(`/api/network/graph${q}`),
        api.get<FraudClusterItem[]>(`/api/network/clusters${q}`),
      ]);
      setGraph(gRes.data);
      setClusters(cRes.data);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [demoOnly]);

  useEffect(() => {
    void loadNetwork();
  }, [loadNetwork]);

  // Compute deterministic layered circular-bipartite coordinates for responsive SVG rendering
  const layout = useMemo(() => {
    if (!graph) return { positions: new Map<string, { x: number; y: number }>() };
    const positions = new Map<string, { x: number; y: number }>();
    const reviewers = graph.nodes.filter((n) => n.node_type === 'reviewer');
    const products = graph.nodes.filter((n) => n.node_type === 'product');
    const reviews = graph.nodes.filter((n) => n.node_type === 'review');

    const cx = 420;
    const cy = 240;

    products.forEach((p, idx) => {
      const angle = (2 * Math.PI * idx) / Math.max(1, products.length);
      const r = products.length > 1 ? 65 : 0;
      positions.set(p.id, { x: cx + r * Math.cos(angle), y: cy + r * Math.sin(angle) });
    });
    reviews.forEach((rv, idx) => {
      const angle = (2 * Math.PI * idx) / Math.max(1, reviews.length);
      positions.set(rv.id, { x: cx + 145 * Math.cos(angle), y: cy + 125 * Math.sin(angle) });
    });
    reviewers.forEach((rev, idx) => {
      const angle = (2 * Math.PI * idx) / Math.max(1, reviewers.length);
      positions.set(rev.id, { x: cx + 275 * Math.cos(angle), y: cy + 195 * Math.sin(angle) });
    });
    return { positions };
  }, [graph]);

  const selectedNode = graph?.nodes.find((n) => n.id === selectedNodeId) ?? null;

  const updateClusterStatus = async (clusterId: string, status: string) => {
    try {
      await api.patch(`/api/network/clusters/${clusterId}`, { status });
      await loadNetwork();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <AppLayout
      title="Fraud Network Explorer — Review Mafia Detection"
      subtitle="NetworkX reviewer-product-review relationship graph & coordinated cluster indicators"
    >
      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadNetwork} />
      ) : !graph || graph.nodes.length === 0 ? (
        <EmptyState title="No network data" subtitle="Submit reviews or seed demo data to visualize reviewer graphs." />
      ) : (
        <div className="space-y-6">
          <div className="rounded-xl border border-indigo-500/30 bg-indigo-500/10 px-4 py-2.5 text-xs text-indigo-200">
            <strong>Investigative Policy:</strong> Connected clusters indicate coordinated structural or textual
            patterns requiring analyst verification — never automatic proof of criminal fraud.
          </div>

          <div className="grid gap-6 lg:grid-cols-12">
            {/* Interactive Graph Canvas */}
            <div className="glass-card p-4 lg:col-span-8">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-3 text-xs">
                  <span className="flex items-center gap-1.5 text-slate-300">
                    <span className="h-2.5 w-2.5 rounded-full bg-purple-500" /> Reviewers
                  </span>
                  <span className="flex items-center gap-1.5 text-slate-300">
                    <span className="h-2.5 w-2.5 rounded-full bg-blue-500" /> Products
                  </span>
                  <span className="flex items-center gap-1.5 text-slate-300">
                    <span className="h-2.5 w-2.5 rounded-full bg-cyan-400" /> Reviews
                  </span>
                  <span className="flex items-center gap-1.5 text-slate-300">
                    <span className="h-0.5 w-4 bg-red-400" /> Similarity/Co-review
                  </span>
                </div>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setZoom((z) => Math.max(0.6, Number((z - 0.15).toFixed(2))))}
                    className="rounded border border-slate-700 p-1.5 text-slate-300 hover:bg-navy-800"
                    aria-label="Zoom out"
                  >
                    <ZoomOut className="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => setZoom((z) => Math.min(1.8, Number((z + 0.15).toFixed(2))))}
                    className="rounded border border-slate-700 p-1.5 text-slate-300 hover:bg-navy-800"
                    aria-label="Zoom in"
                  >
                    <ZoomIn className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>

              <div className="overflow-hidden rounded-xl border border-slate-800 bg-navy-950">
                <svg viewBox="0 0 840 480" className="h-[420px] w-full">
                  <g transform={`translate(${420 * (1 - zoom)}, ${240 * (1 - zoom)}) scale(${zoom})`}>
                    {graph.edges.map((e, i) => {
                      const p1 = layout.positions.get(e.source);
                      const p2 = layout.positions.get(e.target);
                      if (!p1 || !p2) return null;
                      const isSusEdge = e.edge_type === 'SIMILAR_TO' || e.edge_type === 'CO_REVIEWED';
                      return (
                        <line
                          key={`${e.source}-${e.target}-${i}`}
                          x1={p1.x}
                          y1={p1.y}
                          x2={p2.x}
                          y2={p2.y}
                          stroke={isSusEdge ? '#f87171' : '#334155'}
                          strokeWidth={isSusEdge ? 1.8 : 0.9}
                          strokeOpacity={isSusEdge ? 0.85 : 0.45}
                          strokeDasharray={e.edge_type === 'CO_REVIEWED' ? '4 3' : undefined}
                        />
                      );
                    })}

                    {graph.nodes.map((n) => {
                      const pos = layout.positions.get(n.id);
                      if (!pos) return null;
                      const fill =
                        n.node_type === 'product'
                          ? '#3b82f6'
                          : n.node_type === 'reviewer'
                          ? '#8b5cf6'
                          : '#22d3ee';
                      const radius = n.node_type === 'product' ? 12 : n.node_type === 'reviewer' ? 9 : 6;
                      const isSelected = selectedNodeId === n.id;

                      return (
                        <g
                          key={n.id}
                          onClick={() => setSelectedNodeId(n.id)}
                          className="cursor-pointer"
                        >
                          <circle
                            cx={pos.x}
                            cy={pos.y}
                            r={isSelected ? radius + 3 : radius}
                            fill={fill}
                            stroke={isSelected ? '#ffffff' : '#050814'}
                            strokeWidth={isSelected ? 2.5 : 1.5}
                          />
                          {n.node_type !== 'review' && (
                            <text
                              x={pos.x}
                              y={pos.y - radius - 5}
                              textAnchor="middle"
                              fill="#cbd5e1"
                              fontSize="9"
                            >
                              {n.label.slice(0, 18)}
                            </text>
                          )}
                        </g>
                      );
                    })}
                  </g>
                </svg>
              </div>

              <div className="mt-3 flex flex-wrap items-center justify-between text-xs text-slate-400">
                <span>
                  Graph Entities: {graph.stats.node_count} nodes • {graph.stats.edge_count} edges
                </span>
                <span>
                  {selectedNode
                    ? `Selected ${selectedNode.node_type}: ${selectedNode.label} (degree ${selectedNode.degree})`
                    : 'Click any node to inspect metadata'}
                </span>
              </div>
            </div>

            {/* Detected Clusters Panel */}
            <div className="space-y-4 lg:col-span-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-white">
                <Network className="h-4 w-4 text-purple-400" /> Detected Suspicious Clusters ({clusters.length})
              </div>
              {clusters.length === 0 ? (
                <EmptyState
                  title="No suspicious clusters"
                  subtitle="No reviewer groups met coordination or similarity thresholds."
                />
              ) : (
                clusters.map((c) => (
                  <div key={c.id} className="glass-card space-y-3 p-4 text-xs">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className="font-mono font-bold text-white">{c.cluster_code}</span>
                        <DemoBadge isDemo={c.is_synthetic_demo} />
                      </div>
                      <span className="inline-flex items-center gap-1 rounded bg-red-500/20 px-2 py-0.5 font-semibold text-red-300">
                        <ShieldAlert className="h-3 w-3" /> Risk {c.cluster_risk_score.toFixed(0)}
                      </span>
                    </div>

                    <div className="text-slate-300">
                      <div>
                        <strong>Type:</strong> {c.cluster_type.replace(/_/g, ' ')}
                      </div>
                      <div>
                        <strong>Connected Reviewers ({c.reviewer_names.length}):</strong>{' '}
                        {c.reviewer_names.join(', ')}
                      </div>
                      <div>
                        <strong>Products:</strong> {c.product_names.join(', ')}
                      </div>
                      <div>
                        <strong>Density:</strong> {c.density} • <strong>Avg Cosine:</strong> {c.avg_similarity}
                      </div>
                    </div>

                    {(user?.role === 'admin' || user?.role === 'investigator') && (
                      <div className="flex items-center justify-between border-t border-slate-800 pt-2">
                        <span className="text-[11px] uppercase text-slate-400">Status: {c.status}</span>
                        <select
                          value={c.status}
                          onChange={(e) => updateClusterStatus(c.id, e.target.value)}
                          className="rounded border border-slate-700 bg-navy-950 px-2 py-1 text-[11px] text-white"
                        >
                          <option value="open">Open</option>
                          <option value="under_review">Under Review</option>
                          <option value="resolved">Resolved</option>
                          <option value="dismissed">Dismissed</option>
                        </select>
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </AppLayout>
  );
};
