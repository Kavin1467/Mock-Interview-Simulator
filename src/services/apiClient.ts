import type {
  Capabilities,
  CodeSubmissionItem,
  CodingChallenge,
  CodingLanguage,
  DocRole,
  DocumentChunk,
  DocumentItem,
  HistoryTrendItem,
  InterviewQuestionItem,
  InterviewResponseItem,
  QuizQuestionItem,
  QuizSummary,
  RagSearchResult,
  RagStatus,
  SessionAnalyticsPayload,
  SessionCreatePayload,
  SessionItem,
  SkillGapResult,
  VoiceStatus,
} from '@/types/api';

let runtimeBaseUrl = (import.meta.env.VITE_API_URL as string | undefined) || 'http://127.0.0.1:8765';
let runtimeToken = (import.meta.env.VITE_SIDECAR_TOKEN as string | undefined) || '';

export function configureApiClient(baseUrl: string, token: string): void {
  if (baseUrl) runtimeBaseUrl = baseUrl.replace(/\/$/, '');
  runtimeToken = token || '';
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (runtimeToken) {
    headers.set('X-Sidecar-Token', runtimeToken);
  }
  if (!(init.body instanceof FormData) && init.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  let res: Response;
  try {
    res = await fetch(`${runtimeBaseUrl}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, 'Unable to reach the local Python AI sidecar. Check that it is running.');
  }

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body?.detail) message = body.detail;
    } catch {
      // keep default message
    }
    throw new ApiError(res.status, message);
  }

  return (await res.json()) as T;
}

export const apiClient = {
  health: () =>
    request<{ status: string; version: string; phase: string; data_dir: string; db_initialized: boolean }>(
      '/api/health',
    ),
  capabilities: () => request<Capabilities>('/api/capabilities'),
  listDocuments: (role?: DocRole) =>
    request<DocumentItem[]>(role ? `/api/documents?doc_role=${encodeURIComponent(role)}` : '/api/documents'),
  uploadDocument: (file: File, docRole: DocRole) => {
    const form = new FormData();
    form.append('file', file);
    form.append('doc_role', docRole);
    return request<DocumentItem>('/api/documents/upload', {
      method: 'POST',
      body: form,
    });
  },
  updateDocumentRole: (docId: string, docRole: DocRole) =>
    request<DocumentItem>(`/api/documents/${encodeURIComponent(docId)}`, {
      method: 'PATCH',
      body: JSON.stringify({ doc_role: docRole }),
    }),
  deleteDocument: (docId: string) =>
    request<{ deleted: boolean; id: string; removed_vectors?: number }>(
      `/api/documents/${encodeURIComponent(docId)}`,
      {
        method: 'DELETE',
      },
    ),
  getDocumentChunks: (docId: string) =>
    request<DocumentChunk[]>(`/api/documents/${encodeURIComponent(docId)}/chunks`),
  reindexDocument: (docId: string) =>
    request<DocumentItem>(`/api/documents/${encodeURIComponent(docId)}/reindex`, {
      method: 'POST',
    }),
  ragStatus: () => request<RagStatus>('/api/rag/status'),
  ragSearch: (query: string, options?: { top_k?: number; doc_roles?: DocRole[]; doc_ids?: string[] }) =>
    request<RagSearchResult>('/api/rag/search', {
      method: 'POST',
      body: JSON.stringify({
        query,
        top_k: options?.top_k ?? 5,
        doc_roles: options?.doc_roles,
        doc_ids: options?.doc_ids,
      }),
    }),
  analyzeSkillGap: (resumeDocId: string, jdDocId: string) =>
    request<SkillGapResult>('/api/rag/skill-gap', {
      method: 'POST',
      body: JSON.stringify({ resume_doc_id: resumeDocId, jd_doc_id: jdDocId }),
    }),
  rebuildRagIndex: () =>
    request<{ rebuilt: boolean; vector_count: number }>('/api/rag/rebuild', {
      method: 'POST',
    }),
  listSessions: () => request<SessionItem[]>('/api/sessions'),
  createSession: (payload: SessionCreatePayload) =>
    request<SessionItem>('/api/sessions', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  deleteSession: (sessionId: string) =>
    request<{ deleted: boolean; id: string }>(`/api/sessions/${encodeURIComponent(sessionId)}`, {
      method: 'DELETE',
    }),
  generateQuestions: (sessionId: string, count = 5) =>
    request<{ session_id: string; questions: InterviewQuestionItem[]; generated_new: boolean }>(
      `/api/interview/sessions/${encodeURIComponent(sessionId)}/generate-questions`,
      { method: 'POST', body: JSON.stringify({ count }) },
    ),
  listQuestions: (sessionId: string) =>
    request<{ session_id: string; questions: InterviewQuestionItem[] }>(
      `/api/interview/sessions/${encodeURIComponent(sessionId)}/questions`,
    ),
  submitAnswer: (
    sessionId: string,
    payload: {
      question_id: string;
      transcript_text: string;
      input_mode: 'voice' | 'text';
      audio_duration_sec?: number;
      pause_ratio?: number;
      allow_follow_up?: boolean;
    },
  ) =>
    request<{ response: InterviewResponseItem; follow_up_question: InterviewQuestionItem | null }>(
      `/api/interview/sessions/${encodeURIComponent(sessionId)}/answer`,
      { method: 'POST', body: JSON.stringify(payload) },
    ),
  voiceStatus: () => request<VoiceStatus>('/api/voice/status'),
  speakText: (text: string, rate = 175) =>
    request<{ queued: boolean; available: boolean }>('/api/voice/speak', {
      method: 'POST',
      body: JSON.stringify({ text, rate }),
    }),
  stopSpeech: () => request<{ stopped: boolean }>('/api/voice/stop-speech', { method: 'POST' }),
  transcribeAudio: (blob: Blob, filename = 'answer.wav', modelSize = 'tiny') => {
    const form = new FormData();
    form.append('file', blob, filename);
    form.append('model_size', modelSize);
    return request<{
      transcript: string;
      duration_sec: number;
      pause_ratio: number;
      language: string;
      model_size: string;
    }>('/api/voice/transcribe', { method: 'POST', body: form });
  },
  generateQuiz: (sessionId: string, count = 5, timeLimitSec = 30) =>
    request<{ session_id: string; questions: QuizQuestionItem[]; summary: QuizSummary }>(
      `/api/quiz/sessions/${encodeURIComponent(sessionId)}/generate`,
      { method: 'POST', body: JSON.stringify({ count, time_limit_sec: timeLimitSec }) },
    ),
  getQuiz: (sessionId: string) =>
    request<{ session_id: string; questions: QuizQuestionItem[]; summary: QuizSummary }>(
      `/api/quiz/sessions/${encodeURIComponent(sessionId)}`,
    ),
  answerQuiz: (
    sessionId: string,
    payload: {
      attempt_id: string;
      selected_option_index: number | null;
      timed_out: boolean;
      time_taken_ms: number;
    },
  ) =>
    request<{ attempt: QuizQuestionItem; summary: QuizSummary }>(
      `/api/quiz/sessions/${encodeURIComponent(sessionId)}/answer`,
      { method: 'POST', body: JSON.stringify(payload) },
    ),
  listChallenges: () =>
    request<{
      challenges: CodingChallenge[];
      language_availability: Record<CodingLanguage, boolean>;
    }>('/api/coding/challenges'),
  submitCode: (
    sessionId: string,
    payload: { challenge_id: string; language: CodingLanguage; source_code: string },
  ) =>
    request<{ submission: CodeSubmissionItem }>(
      `/api/coding/sessions/${encodeURIComponent(sessionId)}/submit`,
      { method: 'POST', body: JSON.stringify(payload) },
    ),
  listSubmissions: (sessionId: string) =>
    request<{ session_id: string; submissions: CodeSubmissionItem[]; best_score: number | null }>(
      `/api/coding/sessions/${encodeURIComponent(sessionId)}/submissions`,
    ),
  getSessionAnalytics: (sessionId: string) =>
    request<SessionAnalyticsPayload>(
      `/api/analytics/sessions/${encodeURIComponent(sessionId)}`,
    ),
  exportSessionPdf: (sessionId: string) =>
    request<{ pdf_path: string; file_name: string; size_bytes: number }>(
      `/api/analytics/sessions/${encodeURIComponent(sessionId)}/export-pdf`,
      { method: 'POST' },
    ),
  getHistoryTrends: () =>
    request<{ trends: HistoryTrendItem[] }>('/api/analytics/history-trends'),
};
