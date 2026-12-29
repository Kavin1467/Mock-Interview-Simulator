import React from 'react';
import { RefreshCw, Video, VideoOff } from 'lucide-react';
import { useAppStore } from '@/stores/useAppStore';
import type { NavTab } from '@/types/api';

const TAB_TITLES: Record<NavTab, { title: string; subtitle: string }> = {
  setup: {
    title: 'Pre-Interview Setup & Device Check',
    subtitle: 'Verify your microphone, webcam, speakers, and choose your interview mode.',
  },
  documents: {
    title: 'Document Knowledge Base',
    subtitle: 'Upload your resume, job description, project reports, or notes locally.',
  },
  studio: {
    title: 'Interview Studio',
    subtitle: 'Spoken Q&A with live captions, TTS narration, AES scoring & behavior nudges.',
  },
  quiz: {
    title: 'Timed Technical Quiz',
    subtitle: 'Answer role-aligned MCQs with instant explanations and accuracy tracking.',
  },
  coding: {
    title: 'Live Coding Challenge Lab',
    subtitle: 'Monaco editor with sandboxed Python, Java, C++, and JavaScript test execution.',
  },
  analytics: {
    title: 'Analytics Dashboard & PDF Report',
    subtitle: 'Unified readiness score, radar/timeline charts, annotated transcript & export.',
  },
  history: {
    title: 'Session History',
    subtitle: 'Review past mock interviews saved locally in SQLite.',
  },
  settings: {
    title: 'Application Settings',
    subtitle: 'Manage privacy defaults, encrypted API keys, and detected local toolchains.',
  },
};

export const TopBar: React.FC = () => {
  const { activeTab, sidecar, cameraEnabled, setCameraEnabled, restartSidecar } = useAppStore();
  const meta = TAB_TITLES[activeTab];

  const statusColor =
    sidecar.state === 'ready'
      ? 'bg-emerald-400'
      : sidecar.state === 'starting' || sidecar.state === 'stopping'
        ? 'bg-amber-400 animate-pulse'
        : 'bg-rose-400';

  const statusText =
    sidecar.state === 'ready'
      ? `AI Engine Ready · :${sidecar.port}`
      : sidecar.state === 'starting'
        ? 'Starting AI Engine…'
        : sidecar.state === 'stopping'
          ? 'Stopping Engine…'
          : 'AI Engine Offline';

  return (
    <header className="flex shrink-0 items-center justify-between border-b border-slate-800/80 bg-surface-900/60 px-6 py-4 backdrop-blur">
      <div className="min-w-0">
        <h1 className="truncate text-lg font-semibold text-slate-100">{meta.title}</h1>
        <p className="truncate text-xs text-slate-400">{meta.subtitle}</p>
      </div>

      <div className="flex items-center gap-2.5">
        <button
          type="button"
          onClick={() => setCameraEnabled(!cameraEnabled)}
          title="Toggle Camera Optional / Text-Only Mode"
          className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-medium transition ${
            cameraEnabled
              ? 'border-slate-700 bg-surface-800 text-slate-200 hover:border-slate-600'
              : 'border-amber-500/30 bg-amber-500/10 text-amber-300'
          }`}
        >
          {cameraEnabled ? <Video className="h-3.5 w-3.5" /> : <VideoOff className="h-3.5 w-3.5" />}
          {cameraEnabled ? 'Camera On' : 'Camera Off (Fallback)'}
        </button>

        <div className="inline-flex items-center gap-2 rounded-full border border-slate-800 bg-surface-950 px-3 py-1.5 text-xs text-slate-300">
          <span className={`h-2 w-2 rounded-full ${statusColor}`} />
          <span>{statusText}</span>
          {sidecar.state !== 'starting' && (
            <button
              type="button"
              onClick={() => void restartSidecar()}
              title="Restart / Re-check Python AI Engine"
              className="ml-1 text-slate-400 transition hover:text-slate-100"
            >
              <RefreshCw className="h-3 w-3" />
            </button>
          )}
        </div>
      </div>
    </header>
  );
};
