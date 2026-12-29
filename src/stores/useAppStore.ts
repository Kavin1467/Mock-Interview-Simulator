import { create } from 'zustand';
import { apiClient, configureApiClient } from '@/services/apiClient';
import type { Capabilities, NavTab, SidecarInfo } from '@/types/api';

const CONSENT_KEY = 'mis_privacy_consent_at';
const CAMERA_PREF_KEY = 'mis_camera_enabled';
const VOICE_PREF_KEY = 'mis_voice_enabled';

interface AppState {
  activeTab: NavTab;
  consentAcceptedAt: string | null;
  cameraEnabled: boolean;
  voiceEnabled: boolean;
  sidecar: SidecarInfo;
  capabilities: Capabilities | null;
  dataDir: string;
  appVersion: string;
  setActiveTab: (tab: NavTab) => void;
  acceptConsent: (cameraEnabled: boolean, voiceEnabled: boolean) => void;
  revokeConsent: () => void;
  setCameraEnabled: (enabled: boolean) => void;
  setVoiceEnabled: (enabled: boolean) => void;
  initShell: () => Promise<() => void>;
  restartSidecar: () => Promise<void>;
  refreshCapabilities: () => Promise<void>;
}

const initialSidecar: SidecarInfo = {
  state: 'idle',
  baseUrl: '',
  wsBaseUrl: '',
  port: 0,
  token: '',
  pid: null,
  error: null,
  isPackagedSidecar: false,
};

export const useAppStore = create<AppState>((set, get) => ({
  activeTab: 'setup',
  consentAcceptedAt: localStorage.getItem(CONSENT_KEY),
  cameraEnabled: localStorage.getItem(CAMERA_PREF_KEY) !== 'false',
  voiceEnabled: localStorage.getItem(VOICE_PREF_KEY) !== 'false',
  sidecar: initialSidecar,
  capabilities: null,
  dataDir: '',
  appVersion: '0.1.0',

  setActiveTab: (tab) => set({ activeTab: tab }),

  acceptConsent: (cameraEnabled, voiceEnabled) => {
    const ts = new Date().toISOString();
    localStorage.setItem(CONSENT_KEY, ts);
    localStorage.setItem(CAMERA_PREF_KEY, String(cameraEnabled));
    localStorage.setItem(VOICE_PREF_KEY, String(voiceEnabled));
    set({ consentAcceptedAt: ts, cameraEnabled, voiceEnabled });
  },

  revokeConsent: () => {
    localStorage.removeItem(CONSENT_KEY);
    set({ consentAcceptedAt: null });
  },

  setCameraEnabled: (enabled) => {
    localStorage.setItem(CAMERA_PREF_KEY, String(enabled));
    set({ cameraEnabled: enabled });
  },

  setVoiceEnabled: (enabled) => {
    localStorage.setItem(VOICE_PREF_KEY, String(enabled));
    set({ voiceEnabled: enabled });
  },

  refreshCapabilities: async () => {
    try {
      const caps = await apiClient.capabilities();
      set({ capabilities: caps });
    } catch {
      // Sidecar may still be starting
    }
  },

  restartSidecar: async () => {
    if (!window.electronAPI) {
      await get().refreshCapabilities();
      return;
    }
    const info = await window.electronAPI.restartSidecar();
    configureApiClient(info.baseUrl, info.token);
    set({ sidecar: info });
    if (info.state === 'ready') {
      await get().refreshCapabilities();
    }
  },

  initShell: async () => {
    if (window.electronAPI) {
      const [info, dataDir, appVersion] = await Promise.all([
        window.electronAPI.getSidecarInfo(),
        window.electronAPI.getDataDir(),
        window.electronAPI.getAppVersion(),
      ]);

      configureApiClient(info.baseUrl, info.token);
      set({ sidecar: info, dataDir, appVersion });

      if (info.state === 'ready') {
        void get().refreshCapabilities();
      }

      const unsubscribe = window.electronAPI.onSidecarStatus((next: SidecarInfo) => {
        configureApiClient(next.baseUrl, next.token);
        set({ sidecar: next });
        if (next.state === 'ready') {
          void get().refreshCapabilities();
        }
      });

      return unsubscribe;
    }

    // Browser dev fallback (connects to standalone uvicorn on 127.0.0.1:8765)
    const fallbackUrl = (import.meta.env.VITE_API_URL as string | undefined) || 'http://127.0.0.1:8765';
    try {
      const health = await apiClient.health();
      set({
        dataDir: health.data_dir,
        appVersion: health.version,
        sidecar: {
          state: 'ready',
          baseUrl: fallbackUrl,
          wsBaseUrl: fallbackUrl.replace(/^http/, 'ws'),
          port: 8765,
          token: '',
          pid: null,
          error: null,
          isPackagedSidecar: false,
        },
      });
      await get().refreshCapabilities();
    } catch (err) {
      set({
        sidecar: {
          ...initialSidecar,
          state: 'error',
          error:
            err instanceof Error
              ? err.message
              : 'Sidecar unreachable. Run FastAPI locally or launch via Electron.',
        },
      });
    }

    return () => {};
  },
}));
