import React, { useState } from 'react';
import { Camera, FileLock2, Mic, ArrowRight, VideoOff } from 'lucide-react';
import logoPng from '@/assets/logo.png';
import { useAppStore } from '@/stores/useAppStore';

export const ConsentScreen: React.FC = () => {
  const acceptConsent = useAppStore((s) => s.acceptConsent);
  const [cameraOptIn, setCameraOptIn] = useState(true);
  const [voiceOptIn, setVoiceOptIn] = useState(true);
  const [acknowledged, setAcknowledged] = useState(false);

  return (
    <div className="flex h-full items-center justify-center bg-surface-950 p-6">
      <div className="panel w-full max-w-2xl p-8">
        <div className="flex items-center gap-4">
          <img
            src={logoPng}
            alt="Interview Simulator logo"
            className="h-14 w-14 shrink-0 rounded-2xl shadow-lg shadow-indigo-950/60"
          />
          <div>
            <h1 className="text-xl font-semibold text-slate-100">
              Welcome to Interview Simulator
            </h1>
            <p className="text-sm text-slate-400">
              Privacy-first local processing — everything runs right on your Windows PC.
            </p>
          </div>
        </div>

        <div className="mt-6 grid gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-slate-800 bg-surface-950/80 p-4">
            <Camera className="h-5 w-5 text-brand-400" />
            <h3 className="mt-2 text-sm font-medium text-slate-100">Webcam Video</h3>
            <p className="mt-1 text-xs leading-relaxed text-slate-400">
              Analyzed live in RAM only. Raw video frames are never recorded or uploaded.
            </p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-surface-950/80 p-4">
            <Mic className="h-5 w-5 text-brand-400" />
            <h3 className="mt-2 text-sm font-medium text-slate-100">Microphone Audio</h3>
            <p className="mt-1 text-xs leading-relaxed text-slate-400">
              Transcribed locally with offline speech models to evaluate pace and filler words.
            </p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-surface-950/80 p-4">
            <FileLock2 className="h-5 w-5 text-brand-400" />
            <h3 className="mt-2 text-sm font-medium text-slate-100">Your Documents</h3>
            <p className="mt-1 text-xs leading-relaxed text-slate-400">
              Resumes, JDs, and notes stay strictly in <code>%APPDATA%</code> on this machine.
            </p>
          </div>
        </div>

        <div className="mt-6 space-y-3 rounded-xl border border-slate-800 bg-surface-850/60 p-4">
          <label className="flex cursor-pointer items-center justify-between gap-4">
            <div>
              <div className="text-sm font-medium text-slate-100">
                Enable Webcam Behavior Analysis
              </div>
              <div className="text-xs text-slate-400">
                Turn off anytime for a Camera-Optional / Text-Only experience.
              </div>
            </div>
            <input
              type="checkbox"
              checked={cameraOptIn}
              onChange={(e) => setCameraOptIn(e.target.checked)}
              className="h-4 w-4 accent-brand-500"
            />
          </label>
          <div className="border-t border-slate-800" />
          <label className="flex cursor-pointer items-center justify-between gap-4">
            <div>
              <div className="text-sm font-medium text-slate-100">
                Enable Microphone Voice Input
              </div>
              <div className="text-xs text-slate-400">
                Disable if you prefer typing answers instead of speaking aloud.
              </div>
            </div>
            <input
              type="checkbox"
              checked={voiceOptIn}
              onChange={(e) => setVoiceOptIn(e.target.checked)}
              className="h-4 w-4 accent-brand-500"
            />
          </label>
        </div>

        <label className="mt-5 flex cursor-pointer items-start gap-2.5 text-xs text-slate-300">
          <input
            type="checkbox"
            checked={acknowledged}
            onChange={(e) => setAcknowledged(e.target.checked)}
            className="mt-0.5 h-4 w-4 accent-brand-500"
          />
          <span>
            I understand that uploaded documents, audio transcripts, and numerical behavioral
            metrics are stored locally in SQLite inside my Windows user profile and can be deleted
            at any time.
          </span>
        </label>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={() => acceptConsent(false, false)}
            className="btn-secondary"
          >
            <VideoOff className="h-4 w-4" />
            Continue in Text-Only Mode
          </button>

          <button
            type="button"
            disabled={!acknowledged}
            onClick={() => acceptConsent(cameraOptIn, voiceOptIn)}
            className="btn-primary px-5"
          >
            Accept &amp; Enter Setup
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );
};
