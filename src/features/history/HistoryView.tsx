import React, { useEffect, useState } from 'react';
import { Trash2, ArrowUpRight, BarChart3, Loader2 } from 'lucide-react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Banner } from '@/components/common/ErrorBanner';
import { apiClient } from '@/services/apiClient';
import { useAppStore } from '@/stores/useAppStore';
import { useSessionStore } from '@/stores/useSessionStore';
import { MODE_LABELS, type HistoryTrendItem } from '@/types/api';

export const HistoryView: React.FC = () => {
  const { sidecar, setActiveTab } = useAppStore();
  const { sessions, loading, error, fetchSessions, deleteSession, setActiveSession } =
    useSessionStore();
  const [trends, setTrends] = useState<HistoryTrendItem[]>([]);

  useEffect(() => {
    if (sidecar.state === 'ready') {
      void fetchSessions();
      apiClient
        .getHistoryTrends()
        .then((res) => setTrends(res.trends))
        .catch(() => {});
    }
  }, [sidecar.state, fetchSessions]);

  return (
    <div className="space-y-5">
      {error && <Banner variant="error" message={error} />}

      {trends.length > 0 && (
        <div className="panel p-5">
          <h2 className="text-sm font-semibold text-slate-100">Readiness Progress Over Time</h2>
          <div className="mt-3 h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="title" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                <YAxis domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0c1018',
                    borderColor: '#222b40',
                    borderRadius: '10px',
                    fontSize: '12px',
                  }}
                />
                <Line
                  type="monotone"
                  dataKey="overall_readiness_score"
                  stroke="#818cf8"
                  strokeWidth={2.5}
                  name="Overall Readiness"
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      <div className="panel overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-800/80 px-5 py-3.5">
          <h2 className="text-sm font-semibold text-slate-100">
            Saved Sessions ({sessions.length})
          </h2>
          {loading && <Loader2 className="h-4 w-4 animate-spin text-slate-400" />}
        </div>

        {sessions.length === 0 ? (
          <div className="px-6 py-14 text-center text-sm text-slate-500">
            No interview sessions saved yet. Create one in Setup &amp; Check.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800/80 bg-surface-950/60 text-slate-400">
                <tr>
                  <th className="px-5 py-3 font-medium">Title</th>
                  <th className="px-4 py-3 font-medium">Mode</th>
                  <th className="px-4 py-3 font-medium">Role &amp; Level</th>
                  <th className="px-4 py-3 font-medium">Modalities</th>
                  <th className="px-4 py-3 font-medium">Created</th>
                  <th className="px-5 py-3 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {sessions.map((s) => (
                  <tr key={s.id} className="hover:bg-surface-850/60">
                    <td className="px-5 py-3.5 font-medium text-slate-100">{s.title}</td>
                    <td className="px-4 py-3.5 text-slate-300">{MODE_LABELS[s.mode]}</td>
                    <td className="px-4 py-3.5 text-slate-300">
                      {s.target_role} · <span className="capitalize">{s.difficulty}</span>
                    </td>
                    <td className="px-4 py-3.5 text-slate-400">
                      {s.camera_enabled ? 'Cam' : 'No Cam'} / {s.voice_enabled ? 'Voice' : 'Text'}
                    </td>
                    <td className="px-4 py-3.5 text-slate-400">
                      {new Date(s.created_at).toLocaleString()}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <div className="inline-flex items-center gap-2">
                        <button
                          type="button"
                          title="View Analytics & PDF Report"
                          onClick={() => {
                            setActiveSession(s);
                            setActiveTab('analytics');
                          }}
                          className="rounded-lg border border-brand-500/40 bg-brand-600/15 px-2.5 py-1.5 text-brand-300 hover:bg-brand-600/25"
                        >
                          <BarChart3 className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          title="Open in Interview Studio"
                          onClick={() => {
                            setActiveSession(s);
                            setActiveTab('studio');
                          }}
                          className="rounded-lg border border-slate-700 bg-surface-800 px-2.5 py-1.5 text-slate-200 hover:bg-surface-700"
                        >
                          <ArrowUpRight className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => void deleteSession(s.id)}
                          className="rounded-lg border border-slate-800 p-1.5 text-slate-400 hover:border-rose-500/40 hover:bg-rose-500/10 hover:text-rose-300"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
