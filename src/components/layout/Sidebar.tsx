import React from 'react';
import {
  BarChart3,
  Code2,
  FileText,
  HelpCircle,
  History,
  Mic,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
} from 'lucide-react';
import { useAppStore } from '@/stores/useAppStore';
import { useDocumentStore } from '@/stores/useDocumentStore';
import { useSessionStore } from '@/stores/useSessionStore';
import logoPng from '@/assets/logo.png';
import type { NavTab } from '@/types/api';

const NAV_ITEMS: { id: NavTab; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: 'setup', label: 'Setup & Check', icon: SlidersHorizontal },
  { id: 'documents', label: 'Knowledge Base', icon: FileText },
  { id: 'studio', label: 'Interview Studio', icon: Mic },
  { id: 'quiz', label: 'Technical Quiz', icon: HelpCircle },
  { id: 'coding', label: 'Coding Lab', icon: Code2 },
  { id: 'analytics', label: 'Analytics & PDF', icon: BarChart3 },
  { id: 'history', label: 'Session History', icon: History },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export const Sidebar: React.FC = () => {
  const { activeTab, setActiveTab, appVersion } = useAppStore();
  const docCount = useDocumentStore((s) => s.documents.length);
  const sessionCount = useSessionStore((s) => s.sessions.length);

  return (
    <aside className="flex h-full w-64 shrink-0 flex-col border-r border-slate-800/80 bg-surface-900">
      <div className="flex items-center gap-3 border-b border-slate-800/80 px-5 py-4">
        <img
          src={logoPng}
          alt="Interview Simulator logo"
          className="h-9 w-9 shrink-0 rounded-xl shadow-md shadow-indigo-950/60"
        />
        <div className="min-w-0">
          <div className="truncate text-sm font-semibold text-slate-100">Interview Simulator</div>
          <div className="truncate text-[11px] text-slate-400">AI Interview Coach</div>
        </div>
      </div>

      <nav className="flex-1 space-y-1 p-3">
        {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
          const active = activeTab === id;
          const badge = id === 'documents' ? docCount : id === 'history' ? sessionCount : 0;

          return (
            <button
              key={id}
              type="button"
              onClick={() => setActiveTab(id)}
              className={`flex w-full items-center justify-between rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                active
                  ? 'bg-brand-600/15 text-brand-400 ring-1 ring-brand-500/30'
                  : 'text-slate-400 hover:bg-surface-800 hover:text-slate-100'
              }`}
            >
              <span className="flex items-center gap-3">
                <Icon className="h-4 w-4" />
                {label}
              </span>
              {badge > 0 && (
                <span className="rounded-full bg-surface-800 px-2 py-0.5 text-[11px] text-slate-300">
                  {badge}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      <div className="border-t border-slate-800/80 p-4">
        <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-3">
          <div className="flex items-center gap-2 text-xs font-medium text-emerald-300">
            <ShieldCheck className="h-4 w-4 shrink-0" />
            100% Local Processing
          </div>
          <p className="mt-1 text-[11px] leading-relaxed text-slate-400">
            Video frames, audio, and uploaded files stay on your PC.
          </p>
        </div>
        <div className="mt-3 flex items-center justify-between px-1 text-[11px] text-slate-500">
          <span>Phase 6 Build</span>
          <span>v{appVersion}</span>
        </div>
      </div>
    </aside>
  );
};
