import React, { useEffect, useState } from 'react';
import {
  Download,
  FileCheck2,
  Loader2,
  Sparkles,
} from 'lucide-react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Banner } from '@/components/common/ErrorBanner';
import { apiClient } from '@/services/apiClient';
import { useAppStore } from '@/stores/useAppStore';
import { useSessionStore } from '@/stores/useSessionStore';
import type { SessionAnalyticsPayload } from '@/types/api';

export const AnalyticsView: React.FC = () => {
  const activeSession = useSessionStore((s) => s.activeSession);
  const setActiveTab = useAppStore((s) => s.setActiveTab);

  const [data, setData] = useState<SessionAnalyticsPayload | null>(null);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [pdfPath, setPdfPath] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (!activeSession) {
      setData(null);
      return;
    }
    setLoading(true);
    setError(null);
    apiClient
      .getSessionAnalytics(activeSession.id)
      .then((res) => {
        setData(res);
        setPdfPath(res.report.pdf_path);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load analytics.'))
      .finally(() => setLoading(false));
  }, [activeSession]);

  const handleExportPdf = async () => {
    if (!activeSession) return;
    setExporting(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiClient.exportSessionPdf(activeSession.id);
      setPdfPath(res.pdf_path);
      setNotice(`PDF report saved to: ${res.pdf_path}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'PDF export failed.');
    } finally {
      setExporting(false);
    }
  };

  if (!activeSession) {
    return (
      <div className="panel flex flex-wrap items-center justify-between gap-4 p-8">
        <div>
          <h2 className="text-base font-semibold text-slate-100">No Session Selected</h2>
          <p className="mt-1 text-xs text-slate-400">
            Select a session from Session History or create a new one in Setup &amp; Check.
          </p>
        </div>
        <button type="button" onClick={() => setActiveTab('history')} className="btn-primary text-xs">
          Open History
        </button>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="panel flex items-center justify-center gap-2 py-20 text-sm text-slate-400">
        <Loader2 className="h-5 w-5 animate-spin text-brand-400" />
        Building unified readiness analytics…
      </div>
    );
  }

  if (!data) {
    return error ? <Banner variant="error" message={error} /> : null;
  }

  const { report, radar_data, behavior_timeline, weights_applied, camera_off_adjusted, annotated_qa } = data;
  const gap = report.resume_jd_gap;

  return (
    <div className="space-y-6">
      {error && <Banner variant="error" message={error} onDismiss={() => setError(null)} />}
      {notice && <Banner variant="success" message={notice} onDismiss={() => setNotice(null)} />}

      {/* Overall Readiness Hero */}
      <div className="panel flex flex-wrap items-center justify-between gap-6 p-6">
        <div className="flex items-center gap-5">
          <div className="flex h-20 w-20 flex-col items-center justify-center rounded-2xl border border-brand-500/40 bg-brand-600/15">
            <span className="text-2xl font-bold text-brand-300">
              {Math.round(report.overall_readiness_score)}
            </span>
            <span className="text-[10px] uppercase tracking-wider text-slate-400">/ 100</span>
          </div>
          <div>
            <h2 className="text-lg font-semibold text-slate-100">{data.session.title}</h2>
            <p className="mt-0.5 text-xs text-slate-400">
              Overall Readiness Score · Weights: Tech {Math.round(weights_applied.technical * 100)}%
              / Comm {Math.round(weights_applied.communication * 100)}%
              / Behavior {Math.round(weights_applied.behavior * 100)}%
              {camera_off_adjusted ? ' (camera-off adjusted)' : ''}
            </p>
            <div className="mt-3 flex flex-wrap gap-2 text-xs">
              <span className="rounded-lg border border-indigo-500/30 bg-indigo-500/10 px-2.5 py-1 text-indigo-200">
                Tech &amp; Code: {report.technical_pillar_score}
              </span>
              <span className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-emerald-200">
                Communication: {report.communication_pillar_score}
              </span>
              <span className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-amber-200">
                Behavior: {report.behavior_pillar_score ?? 'N/A'}
              </span>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {pdfPath && window.electronAPI && (
            <button
              type="button"
              onClick={() => void window.electronAPI?.openPath(pdfPath)}
              className="btn-secondary text-xs"
            >
              <FileCheck2 className="h-4 w-4 text-emerald-400" />
              Open PDF
            </button>
          )}
          <button
            type="button"
            disabled={exporting}
            onClick={() => void handleExportPdf()}
            className="btn-primary text-xs"
          >
            {exporting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
            Export PDF Report
          </button>
        </div>
      </div>

      {/* Charts Grid */}
      <div className="grid gap-6 xl:grid-cols-2">
        <div className="panel p-5">
          <h3 className="text-sm font-semibold text-slate-100">Multimodal Skill Radar</h3>
          <div className="mt-3 h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <RadarChart data={radar_data}>
                <PolarGrid stroke="#222b40" />
                <PolarAngleAxis dataKey="metric" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                <PolarRadiusAxis angle={30} domain={[0, 100]} tick={{ fill: '#64748b', fontSize: 10 }} />
                <Radar
                  name="Score"
                  dataKey="score"
                  stroke="#818cf8"
                  fill="#6366f1"
                  fillOpacity={0.35}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0c1018',
                    borderColor: '#222b40',
                    borderRadius: '10px',
                    fontSize: '12px',
                  }}
                />
              </RadarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="panel p-5">
          <h3 className="text-sm font-semibold text-slate-100">
            Behavior &amp; Confidence Timeline
          </h3>
          <div className="mt-3 h-72 w-full">
            {behavior_timeline.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={behavior_timeline}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="sec" tick={{ fill: '#94a3b8', fontSize: 11 }} unit="s" />
                  <YAxis domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0c1018',
                      borderColor: '#222b40',
                      borderRadius: '10px',
                      fontSize: '12px',
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: '11px' }} />
                  <Line type="monotone" dataKey="confidence" stroke="#818cf8" dot={false} strokeWidth={2} name="Confidence" />
                  <Line type="monotone" dataKey="eye_contact" stroke="#34d399" dot={false} strokeWidth={2} name="Eye Contact" />
                  <Line type="monotone" dataKey="posture" stroke="#fbbf24" dot={false} strokeWidth={2} name="Posture" />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center text-xs text-slate-500">
                No webcam behavior samples recorded for this session (Camera-Off mode).
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Recommendations + Resume/JD Gap */}
      <div className="grid gap-6 xl:grid-cols-2">
        <div className="panel p-5">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-brand-400" />
            <h3 className="text-sm font-semibold text-slate-100">Actionable Recommendations</h3>
          </div>
          <ul className="mt-3 space-y-2.5 text-xs text-slate-300">
            {report.recommendations.map((rec, i) => (
              <li
                key={i}
                className="flex gap-2.5 rounded-xl border border-slate-800 bg-surface-950/70 p-3 leading-relaxed"
              >
                <span className="font-mono text-brand-400">{i + 1}.</span>
                <span>{rec}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="panel p-5">
          <h3 className="text-sm font-semibold text-slate-100">Resume vs. JD Match Summary</h3>
          {gap && gap.match_pct !== undefined ? (
            <div className="mt-3 space-y-3 text-xs">
              <div className="text-2xl font-bold text-slate-100">{gap.match_pct}% Match</div>
              <p className="text-slate-300">{gap.summary}</p>
              {gap.matched_skills && gap.matched_skills.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {gap.matched_skills.map((s) => (
                    <span
                      key={s}
                      className="rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[11px] text-emerald-200"
                    >
                      {s}
                    </span>
                  ))}
                </div>
              )}
              {gap.missing_skills && gap.missing_skills.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {gap.missing_skills.map((s) => (
                    <span
                      key={s}
                      className="rounded-md border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[11px] text-amber-200"
                    >
                      Missing: {s}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <p className="mt-3 text-xs text-slate-500">
              Link both a Resume and a Job Description in Setup &amp; Check to include skill-gap
              analysis in your report.
            </p>
          )}
        </div>
      </div>

      {/* Annotated Transcript Review */}
      <div className="panel p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-slate-100">Annotated Interview Transcript</h3>
          <div className="flex gap-3 text-[11px]">
            <span className="text-emerald-300">■ Technical Keywords</span>
            <span className="text-amber-300">■ Filler Words</span>
          </div>
        </div>
        {annotated_qa.length === 0 ? (
          <p className="text-xs text-slate-500">No spoken or text Q&amp;A responses recorded yet.</p>
        ) : (
          <div className="space-y-3">
            {annotated_qa.map((q, idx) => (
              <div
                key={q.id}
                className="rounded-xl border border-slate-800 bg-surface-950/70 p-4 text-xs"
              >
                <div className="font-medium text-slate-100">
                  Q{idx + 1}. {q.prompt_text}
                </div>
                {q.response ? (
                  <>
                    <p className="mt-2 text-sm leading-relaxed text-slate-200">
                      {q.response.annotated_tokens.map((tok, i) =>
                        tok.kind === 'filler' ? (
                          <mark key={i} className="rounded bg-amber-500/25 px-1 text-amber-200">
                            {tok.text}
                          </mark>
                        ) : tok.kind === 'keyword' ? (
                          <mark key={i} className="rounded bg-emerald-500/25 px-1 text-emerald-200">
                            {tok.text}
                          </mark>
                        ) : (
                          <span key={i}>{tok.text}</span>
                        ),
                      )}
                    </p>
                    <div className="mt-2 text-[11px] text-slate-400">
                      Tech {q.response.technical_score} · Comm {q.response.communication_score} ·
                      Fillers {q.response.filler_count} — {q.response.feedback_summary}
                    </div>
                  </>
                ) : (
                  <p className="mt-1 text-slate-500">Not answered.</p>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
