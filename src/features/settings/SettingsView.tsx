import React, { useEffect, useState } from 'react';
import { FolderOpen, KeyRound, ShieldAlert, CheckCircle2, XCircle } from 'lucide-react';
import { Banner } from '@/components/common/ErrorBanner';
import { useAppStore } from '@/stores/useAppStore';

export const SettingsView: React.FC = () => {
  const { dataDir, capabilities, revokeConsent } = useAppStore();
  const [geminiKey, setGeminiKey] = useState('');
  const [hasSavedKey, setHasSavedKey] = useState(false);
  const [secretMsg, setSecretMsg] = useState<string | null>(null);

  useEffect(() => {
    if (window.electronAPI) {
      void window.electronAPI.hasSecret('gemini_api_key').then(setHasSavedKey);
    }
  }, []);

  const saveGeminiKey = async () => {
    if (!window.electronAPI) {
      setSecretMsg('Encrypted OS credential storage is available inside the Electron desktop app.');
      return;
    }
    const res = await window.electronAPI.setSecret('gemini_api_key', geminiKey.trim());
    setHasSavedKey(res.saved);
    setGeminiKey('');
    setSecretMsg(
      res.saved
        ? `Gemini API key saved ${res.encrypted ? '(encrypted via Windows DPAPI)' : '(local store)'}.`
        : 'Gemini API key cleared.',
    );
  };

  return (
    <div className="space-y-6">
      {secretMsg && (
        <Banner variant="success" message={secretMsg} onDismiss={() => setSecretMsg(null)} />
      )}

      {/* Local Storage */}
      <div className="panel flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="min-w-0">
          <h2 className="text-sm font-semibold text-slate-100">Local Data Directory</h2>
          <p className="mt-1 truncate text-xs text-slate-400">
            <code>{dataDir || '%APPDATA%\\MockInterviewSimulator'}</code>
          </p>
        </div>
        <button
          type="button"
          onClick={() => void window.electronAPI?.openDataFolder()}
          disabled={!window.electronAPI}
          className="btn-secondary text-xs"
        >
          <FolderOpen className="h-4 w-4" />
          Open Folder
        </button>
      </div>

      {/* Optional Gemini Key Vault */}
      <div className="panel p-5">
        <div className="flex items-center gap-2">
          <KeyRound className="h-4 w-4 text-brand-400" />
          <h2 className="text-sm font-semibold text-slate-100">
            Optional Hybrid LLM — Gemini API Key
          </h2>
          {hasSavedKey && (
            <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[10px] text-emerald-300">
              Saved
            </span>
          )}
        </div>
        <p className="mt-1 text-xs text-slate-400">
          Stored encrypted on your PC using Windows DPAPI. Leave empty to run completely offline
          with Ollama or rule-based evaluation.
        </p>
        <div className="mt-3 flex flex-wrap gap-2.5">
          <input
            type="password"
            value={geminiKey}
            onChange={(e) => setGeminiKey(e.target.value)}
            placeholder={hasSavedKey ? '•••••••• (enter new key to replace)' : 'AIza...'}
            className="input-dark flex-1 min-w-[240px]"
          />
          <button type="button" onClick={() => void saveGeminiKey()} className="btn-primary text-xs">
            Save Key
          </button>
        </div>
      </div>

      {/* Detected Toolchains */}
      <div className="panel p-5">
        <h2 className="text-sm font-semibold text-slate-100">
          Detected Local Coding Toolchains
        </h2>
        <p className="mt-1 text-xs text-slate-400">
          Probed automatically by the FastAPI sidecar for Phase 5 sandboxed live coding.
        </p>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {capabilities
            ? Object.entries(capabilities.toolchains).map(([lang, info]) => (
                <div
                  key={lang}
                  className="rounded-xl border border-slate-800 bg-surface-950 p-3.5"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold uppercase text-slate-200">{lang}</span>
                    {info.available ? (
                      <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                    ) : (
                      <XCircle className="h-4 w-4 text-slate-600" />
                    )}
                  </div>
                  <div className="mt-1.5 truncate text-[11px] text-slate-400">
                    {info.available ? info.version || 'Available' : 'Not on PATH'}
                  </div>
                </div>
              ))
            : (
              <p className="text-xs text-slate-500">Connect the AI sidecar to inspect toolchains.</p>
            )}
        </div>
      </div>

      {/* Privacy Consent Reset */}
      <div className="panel flex flex-wrap items-center justify-between gap-4 border-rose-500/20 p-5">
        <div className="flex items-center gap-3">
          <ShieldAlert className="h-5 w-5 text-amber-400" />
          <div>
            <h2 className="text-sm font-semibold text-slate-100">Review Privacy Consent</h2>
            <p className="text-xs text-slate-400">
              Show the local-only privacy consent screen again on next view.
            </p>
          </div>
        </div>
        <button type="button" onClick={revokeConsent} className="btn-secondary text-xs">
          Re-open Consent Screen
        </button>
      </div>
    </div>
  );
};
