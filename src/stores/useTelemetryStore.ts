import { create } from 'zustand';
import { useAppStore } from '@/stores/useAppStore';
import type { BehaviorSample, BehaviorSummary, BehaviorTelemetryPacket } from '@/types/api';

interface TelemetryState {
  running: boolean;
  connected: boolean;
  backend: string;
  error: string | null;
  latest: BehaviorSample | null;
  history: BehaviorSample[];
  summary: BehaviorSummary | null;
  ws: WebSocket | null;
  startTracking: (sessionId?: string | null) => Promise<void>;
  stopTracking: () => Promise<void>;
  clearHistory: () => void;
}

export const useTelemetryStore = create<TelemetryState>((set, get) => ({
  running: false,
  connected: false,
  backend: 'not_started',
  error: null,
  latest: null,
  history: [],
  summary: null,
  ws: null,

  clearHistory: () => set({ history: [], latest: null, summary: null, error: null }),

  startTracking: async (sessionId) => {
    const { sidecar } = useAppStore.getState();
    const baseUrl = sidecar.baseUrl || 'http://127.0.0.1:8765';
    const wsBase = sidecar.wsBaseUrl || 'ws://127.0.0.1:8765';
    const token = sidecar.token || '';

    set({ error: null, summary: null });

    try {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (token) headers['X-Sidecar-Token'] = token;

      await fetch(`${baseUrl}/api/behavior/start`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ session_id: sessionId || null, camera_index: 0 }),
      });

      get().ws?.close();
      const wsUrl = token
        ? `${wsBase}/ws/behavior?token=${encodeURIComponent(token)}`
        : `${wsBase}/ws/behavior`;
      const ws = new WebSocket(wsUrl);

      ws.onopen = () => set({ connected: true, running: true });
      ws.onmessage = (evt) => {
        try {
          const packet = JSON.parse(evt.data as string) as BehaviorTelemetryPacket;
          if (packet.type === 'behavior_telemetry') {
            set((state) => ({
              running: packet.running,
              backend: packet.analyzer_backend || state.backend,
              error: packet.error,
              latest: packet.sample ?? state.latest,
              history: packet.sample
                ? [...state.history.slice(-119), packet.sample]
                : state.history,
            }));
          }
        } catch {
          // ignore malformed packet
        }
      };
      ws.onerror = () => set({ error: 'WebSocket connection to /ws/behavior failed.' });
      ws.onclose = () => set({ connected: false, ws: null });

      set({ ws, running: true });
    } catch (err) {
      set({
        running: false,
        error: err instanceof Error ? err.message : 'Unable to start camera behavior analyzer.',
      });
    }
  },

  stopTracking: async () => {
    const { sidecar } = useAppStore.getState();
    const baseUrl = sidecar.baseUrl || 'http://127.0.0.1:8765';
    const token = sidecar.token || '';

    get().ws?.close();
    set({ ws: null, connected: false, running: false });

    try {
      const headers: Record<string, string> = {};
      if (token) headers['X-Sidecar-Token'] = token;
      const res = await fetch(`${baseUrl}/api/behavior/stop`, { method: 'POST', headers });
      if (res.ok) {
        const data = (await res.json()) as { summary?: BehaviorSummary | null };
        set({ summary: data.summary ?? null });
      }
    } catch {
      // ignore on shutdown
    }
  },
}));
