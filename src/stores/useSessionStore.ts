import { create } from 'zustand';
import { apiClient } from '@/services/apiClient';
import type { SessionCreatePayload, SessionItem } from '@/types/api';

interface SessionState {
  sessions: SessionItem[];
  activeSession: SessionItem | null;
  loading: boolean;
  error: string | null;
  fetchSessions: () => Promise<void>;
  createSession: (payload: SessionCreatePayload) => Promise<SessionItem>;
  setActiveSession: (session: SessionItem | null) => void;
  deleteSession: (sessionId: string) => Promise<void>;
}

export const useSessionStore = create<SessionState>((set, get) => ({
  sessions: [],
  activeSession: null,
  loading: false,
  error: null,

  fetchSessions: async () => {
    set({ loading: true, error: null });
    try {
      const sessions = await apiClient.listSessions();
      set({ sessions, loading: false });
    } catch (err) {
      set({
        loading: false,
        error: err instanceof Error ? err.message : 'Failed to load session history.',
      });
    }
  },

  createSession: async (payload) => {
    set({ error: null });
    const created = await apiClient.createSession(payload);
    set({
      sessions: [created, ...get().sessions],
      activeSession: created,
    });
    return created;
  },

  setActiveSession: (session) => set({ activeSession: session }),

  deleteSession: async (sessionId) => {
    set({ error: null });
    try {
      await apiClient.deleteSession(sessionId);
      set({
        sessions: get().sessions.filter((s) => s.id !== sessionId),
        activeSession: get().activeSession?.id === sessionId ? null : get().activeSession,
      });
    } catch (err) {
      set({ error: err instanceof Error ? err.message : 'Failed to delete session.' });
    }
  },
}));
