import React from 'react';
import { useTelemetryStore } from '@/stores/useTelemetryStore';

function dotClass(score: number | null | undefined): string {
  if (score === null || score === undefined) return 'bg-slate-500';
  if (score >= 75) return 'bg-emerald-400';
  if (score >= 55) return 'bg-amber-400';
  return 'bg-rose-400';
}

const NUDGE_LABELS: Record<string, string> = {
  good: 'Great presence',
  look_at_camera: 'Gaze slightly off-camera',
  relax_posture: 'Sit upright & center head',
  steady_head: 'Slow down head movement',
  face_missing: 'Face not in frame',
};

export const BehaviorNudgeBar: React.FC = () => {
  const { latest, running, connected, error } = useTelemetryStore();

  if (error) {
    return (
      <div className="inline-flex items-center gap-2 rounded-full border border-rose-500/30 bg-rose-500/10 px-3 py-1 text-[11px] text-rose-200">
        <span className="h-2 w-2 rounded-full bg-rose-400" />
        {error}
      </div>
    );
  }

  if (!running || !latest) {
    return (
      <div className="inline-flex items-center gap-2 rounded-full border border-slate-800 bg-surface-950 px-3 py-1 text-[11px] text-slate-400">
        <span className="h-2 w-2 rounded-full bg-slate-600" />
        Behavior monitor idle
      </div>
    );
  }

  return (
    <div className="flex flex-wrap items-center gap-2 text-[11px]">
      <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-800 bg-surface-950 px-2.5 py-1 text-slate-200">
        <span className={`h-2 w-2 rounded-full ${dotClass(latest.eye_contact_score)}`} />
        Eye Contact {latest.eye_contact_score !== null ? `${Math.round(latest.eye_contact_score)}%` : '—'}
      </span>
      <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-800 bg-surface-950 px-2.5 py-1 text-slate-200">
        <span className={`h-2 w-2 rounded-full ${dotClass(latest.composure_score)}`} />
        Mood: <span className="capitalize">{latest.dominant_emotion}</span>
      </span>
      <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-800 bg-surface-950 px-2.5 py-1 text-slate-200">
        <span className={`h-2 w-2 rounded-full ${dotClass(latest.posture_score)}`} />
        Posture {latest.posture_score !== null ? `${Math.round(latest.posture_score)}%` : '—'}
      </span>
      <span
        className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 ${
          latest.nudge === 'good'
            ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
            : 'border-amber-500/30 bg-amber-500/10 text-amber-300'
        }`}
      >
        {connected ? '●' : '○'} {NUDGE_LABELS[latest.nudge] || latest.nudge}
      </span>
    </div>
  );
};
