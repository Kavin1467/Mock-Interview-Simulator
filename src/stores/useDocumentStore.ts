import { create } from 'zustand';
import { apiClient } from '@/services/apiClient';
import type {
  DocRole,
  DocumentItem,
  RagSearchResult,
  RagStatus,
  SkillGapResult,
} from '@/types/api';

interface DocumentState {
  documents: DocumentItem[];
  ragStatus: RagStatus | null;
  skillGap: SkillGapResult | null;
  searchResult: RagSearchResult | null;
  loading: boolean;
  uploading: boolean;
  searching: boolean;
  analyzingGap: boolean;
  error: string | null;
  notice: string | null;
  clearMessages: () => void;
  fetchDocuments: () => Promise<void>;
  fetchRagStatus: () => Promise<void>;
  uploadFiles: (files: File[], role: DocRole) => Promise<void>;
  retagDocument: (docId: string, role: DocRole) => Promise<void>;
  reindexDocument: (docId: string) => Promise<void>;
  deleteDocument: (docId: string) => Promise<void>;
  runSkillGap: (resumeDocId: string, jdDocId: string) => Promise<void>;
  searchKnowledgeBase: (query: string, docRoles?: DocRole[]) => Promise<void>;
}

export const useDocumentStore = create<DocumentState>((set, get) => ({
  documents: [],
  ragStatus: null,
  skillGap: null,
  searchResult: null,
  loading: false,
  uploading: false,
  searching: false,
  analyzingGap: false,
  error: null,
  notice: null,

  clearMessages: () => set({ error: null, notice: null }),

  fetchDocuments: async () => {
    set({ loading: true, error: null });
    try {
      const [docs, status] = await Promise.all([
        apiClient.listDocuments(),
        apiClient.ragStatus().catch(() => null),
      ]);
      set({ documents: docs, ragStatus: status, loading: false });
    } catch (err) {
      set({
        loading: false,
        error: err instanceof Error ? err.message : 'Failed to load documents.',
      });
    }
  },

  fetchRagStatus: async () => {
    try {
      const status = await apiClient.ragStatus();
      set({ ragStatus: status });
    } catch {
      // Ignore while sidecar starts
    }
  },

  uploadFiles: async (files, role) => {
    if (!files.length) return;
    set({ uploading: true, error: null, notice: null });
    const errors: string[] = [];
    let successCount = 0;

    for (const file of files) {
      try {
        await apiClient.uploadDocument(file, role);
        successCount += 1;
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Upload failed.';
        errors.push(`${file.name}: ${msg}`);
      }
    }

    await get().fetchDocuments();
    set({
      uploading: false,
      notice:
        successCount > 0
          ? `Parsed & indexed ${successCount} document${successCount > 1 ? 's' : ''} into local FAISS.`
          : null,
      error: errors.length > 0 ? errors.join(' | ') : null,
    });
  },

  retagDocument: async (docId, role) => {
    set({ error: null });
    try {
      const updated = await apiClient.updateDocumentRole(docId, role);
      set({
        documents: get().documents.map((d) => (d.id === docId ? updated : d)),
      });
    } catch (err) {
      set({ error: err instanceof Error ? err.message : 'Failed to update document role.' });
    }
  },

  reindexDocument: async (docId) => {
    set({ error: null, notice: null });
    try {
      const updated = await apiClient.reindexDocument(docId);
      set({
        documents: get().documents.map((d) => (d.id === docId ? updated : d)),
        notice: `Re-indexed '${updated.file_name}' (${updated.chunk_count} chunks).`,
      });
      await get().fetchRagStatus();
    } catch (err) {
      set({ error: err instanceof Error ? err.message : 'Failed to re-index document.' });
    }
  },

  deleteDocument: async (docId) => {
    set({ error: null });
    try {
      await apiClient.deleteDocument(docId);
      set({
        documents: get().documents.filter((d) => d.id !== docId),
        skillGap:
          get().skillGap?.resume_doc_id === docId || get().skillGap?.jd_doc_id === docId
            ? null
            : get().skillGap,
        notice: 'Document and its FAISS embeddings removed locally.',
      });
      await get().fetchRagStatus();
    } catch (err) {
      set({ error: err instanceof Error ? err.message : 'Failed to delete document.' });
    }
  },

  runSkillGap: async (resumeDocId, jdDocId) => {
    set({ analyzingGap: true, error: null });
    try {
      const result = await apiClient.analyzeSkillGap(resumeDocId, jdDocId);
      set({ skillGap: result, analyzingGap: false });
    } catch (err) {
      set({
        analyzingGap: false,
        error: err instanceof Error ? err.message : 'Skill gap analysis failed.',
      });
    }
  },

  searchKnowledgeBase: async (query, docRoles) => {
    if (!query.trim()) return;
    set({ searching: true, error: null });
    try {
      const res = await apiClient.ragSearch(query.trim(), {
        top_k: 5,
        doc_roles: docRoles && docRoles.length > 0 ? docRoles : undefined,
      });
      set({ searchResult: res, searching: false });
    } catch (err) {
      set({
        searching: false,
        error: err instanceof Error ? err.message : 'Semantic search failed.',
      });
    }
  },
}));
