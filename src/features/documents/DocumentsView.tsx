import React, { useEffect, useRef, useState } from 'react';
import {
  CheckCircle2,
  Database,
  FileText,
  FileUp,
  Loader2,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { Banner } from '@/components/common/ErrorBanner';
import { apiClient } from '@/services/apiClient';
import { useAppStore } from '@/stores/useAppStore';
import { useDocumentStore } from '@/stores/useDocumentStore';
import { DOC_ROLE_LABELS, type DocRole, type DocumentChunk } from '@/types/api';

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

const ROLE_BADGE_CLASSES: Record<DocRole, string> = {
  resume: 'border-indigo-500/30 bg-indigo-500/10 text-indigo-300',
  job_description: 'border-sky-500/30 bg-sky-500/10 text-sky-300',
  project_report: 'border-violet-500/30 bg-violet-500/10 text-violet-300',
  study_notes: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300',
};

export const DocumentsView: React.FC = () => {
  const sidecarState = useAppStore((s) => s.sidecar.state);
  const {
    documents,
    ragStatus,
    skillGap,
    searchResult,
    loading,
    uploading,
    searching,
    analyzingGap,
    error,
    notice,
    fetchDocuments,
    uploadFiles,
    retagDocument,
    reindexDocument,
    deleteDocument,
    runSkillGap,
    searchKnowledgeBase,
    clearMessages,
  } = useDocumentStore();

  const [selectedRole, setSelectedRole] = useState<DocRole>('resume');
  const [isDragging, setIsDragging] = useState(false);
  const [selectedResumeId, setSelectedResumeId] = useState('');
  const [selectedJdId, setSelectedJdId] = useState('');
  const [query, setQuery] = useState('');
  const [queryRoleFilter, setQueryRoleFilter] = useState<DocRole | 'all'>('all');
  const [expandedDocId, setExpandedDocId] = useState<string | null>(null);
  const [chunksPreview, setChunksPreview] = useState<DocumentChunk[]>([]);
  const [loadingChunks, setLoadingChunks] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const resumes = documents.filter((d) => d.doc_role === 'resume');
  const jds = documents.filter((d) => d.doc_role === 'job_description');

  useEffect(() => {
    if (sidecarState === 'ready') {
      void fetchDocuments();
    }
  }, [sidecarState, fetchDocuments]);

  useEffect(() => {
    if (!selectedResumeId && resumes[0]) setSelectedResumeId(resumes[0].id);
    if (!selectedJdId && jds[0]) setSelectedJdId(jds[0].id);
  }, [resumes, jds, selectedResumeId, selectedJdId]);

  const handleFiles = (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    void uploadFiles(Array.from(fileList), selectedRole);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const toggleChunks = async (docId: string) => {
    if (expandedDocId === docId) {
      setExpandedDocId(null);
      setChunksPreview([]);
      return;
    }
    setExpandedDocId(docId);
    setLoadingChunks(true);
    try {
      const list = await apiClient.getDocumentChunks(docId);
      setChunksPreview(list);
    } catch {
      setChunksPreview([]);
    } finally {
      setLoadingChunks(false);
    }
  };

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    void searchKnowledgeBase(query, queryRoleFilter === 'all' ? undefined : [queryRoleFilter]);
  };

  return (
    <div className="space-y-6">
      {error && <Banner variant="error" message={error} onDismiss={clearMessages} />}
      {notice && <Banner variant="success" message={notice} onDismiss={clearMessages} />}

      {/* Local RAG Status Strip */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-surface-900/70 px-4 py-3 text-xs">
        <div className="flex items-center gap-2.5 text-slate-300">
          <Database className="h-4 w-4 text-brand-400" />
          <span className="font-medium text-slate-100">Local RAG Index</span>
          {ragStatus ? (
            <span className="text-slate-400">
              • {ragStatus.vector_store_backend.toUpperCase()} ({ragStatus.vector_count} vectors,{' '}
              {ragStatus.dimension}d) • Embedder:{' '}
              <code className="text-slate-300">{ragStatus.embedding_backend}</code>
            </span>
          ) : (
            <span className="text-slate-500">Connecting…</span>
          )}
        </div>
        <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[11px] text-emerald-300">
          Offline Local Search
        </span>
      </div>

      {/* Drag & Drop Uploader */}
      <div className="panel p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-100">Upload &amp; Index Document</h2>
            <p className="text-xs text-slate-400">
              Supported: <code>.pdf</code>, <code>.docx</code>, <code>.txt</code>, <code>.md</code>{' '}
              — parsed, chunked, skill-tagged &amp; embedded locally into FAISS.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            {(Object.keys(DOC_ROLE_LABELS) as DocRole[]).map((role) => (
              <button
                key={role}
                type="button"
                onClick={() => setSelectedRole(role)}
                className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                  selectedRole === role
                    ? 'border-brand-500/50 bg-brand-600/20 text-brand-300'
                    : 'border-slate-800 bg-surface-950 text-slate-400 hover:border-slate-700 hover:text-slate-200'
                }`}
              >
                {DOC_ROLE_LABELS[role]}
              </button>
            ))}
          </div>
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setIsDragging(false);
            handleFiles(e.dataTransfer.files);
          }}
          onClick={() => fileInputRef.current?.click()}
          className={`flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-10 text-center transition ${
            isDragging
              ? 'border-brand-400 bg-brand-500/10'
              : 'border-slate-700/80 bg-surface-950/60 hover:border-slate-600 hover:bg-surface-950'
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".pdf,.docx,.txt,.md"
            className="hidden"
            onChange={(e) => handleFiles(e.target.files)}
          />
          {uploading ? (
            <Loader2 className="h-9 w-9 animate-spin text-brand-400" />
          ) : (
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-surface-800 text-brand-400">
              <FileUp className="h-6 w-6" />
            </div>
          )}
          <div className="mt-3 text-sm font-medium text-slate-200">
            {uploading
              ? 'Parsing, extracting skills & indexing vectors…'
              : `Drop files here or click to browse (${DOC_ROLE_LABELS[selectedRole]})`}
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Password-protected PDFs, corrupt archives, and duplicates are caught automatically.
          </p>
        </div>
      </div>

      {/* Resume-to-JD Skill Gap + Semantic RAG Search Grid */}
      <div className="grid gap-6 xl:grid-cols-2">
        {/* Skill Gap Analysis */}
        <div className="panel p-5">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-brand-400" />
            <h2 className="text-sm font-semibold text-slate-100">
              Resume-to-JD Skill Gap Analysis
            </h2>
          </div>

          <div className="mt-3 grid gap-2.5 sm:grid-cols-2">
            <select
              value={selectedResumeId}
              onChange={(e) => setSelectedResumeId(e.target.value)}
              className="input-dark py-2 text-xs"
            >
              <option value="">Choose Resume…</option>
              {resumes.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.file_name}
                </option>
              ))}
            </select>
            <select
              value={selectedJdId}
              onChange={(e) => setSelectedJdId(e.target.value)}
              className="input-dark py-2 text-xs"
            >
              <option value="">Choose Job Description…</option>
              {jds.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.file_name}
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            disabled={!selectedResumeId || !selectedJdId || analyzingGap}
            onClick={() => void runSkillGap(selectedResumeId, selectedJdId)}
            className="btn-primary mt-3 w-full py-2 text-xs"
          >
            {analyzingGap ? 'Analyzing Match…' : 'Analyze Skill Gap'}
          </button>

          {skillGap && (
            <div className="mt-4 space-y-3 rounded-xl border border-slate-800 bg-surface-950/70 p-4">
              <div className="flex items-center justify-between">
                <div>
                  <div className="text-xs text-slate-400">Overall Match Score</div>
                  <div className="text-2xl font-bold text-slate-100">{skillGap.match_pct}%</div>
                </div>
                <div className="text-right text-[11px] text-slate-400">
                  <div>Semantic Alignment</div>
                  <div className="font-medium text-slate-200">
                    {skillGap.semantic_alignment_pct}%
                  </div>
                </div>
              </div>
              <div className="h-2 overflow-hidden rounded-full bg-surface-800">
                <div
                  className={`h-full rounded-full ${
                    skillGap.match_pct >= 75
                      ? 'bg-emerald-400'
                      : skillGap.match_pct >= 50
                        ? 'bg-amber-400'
                        : 'bg-rose-400'
                  }`}
                  style={{ width: `${skillGap.match_pct}%` }}
                />
              </div>
              <p className="text-xs leading-relaxed text-slate-300">{skillGap.summary}</p>

              {skillGap.matched_skills.length > 0 && (
                <div>
                  <div className="mb-1 text-[11px] font-medium text-emerald-300">
                    Matched ({skillGap.matched_skills.length})
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {skillGap.matched_skills.map((s) => (
                      <span
                        key={s}
                        className="rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[11px] text-emerald-200"
                      >
                        {s}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {skillGap.missing_skills.length > 0 && (
                <div>
                  <div className="mb-1 text-[11px] font-medium text-amber-300">
                    Missing / Focus Areas ({skillGap.missing_skills.length})
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {skillGap.missing_skills.map((s) => (
                      <span
                        key={s}
                        className="rounded-md border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[11px] text-amber-200"
                      >
                        {s}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Semantic Knowledge Search */}
        <div className="panel p-5">
          <div className="flex items-center gap-2">
            <Search className="h-4 w-4 text-brand-400" />
            <h2 className="text-sm font-semibold text-slate-100">
              Test Local Semantic Retrieval (RAG)
            </h2>
          </div>

          <form onSubmit={handleSearch} className="mt-3 flex flex-wrap gap-2">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="e.g., database migrations in Flask project…"
              className="input-dark flex-1 min-w-[180px] py-2 text-xs"
            />
            <select
              value={queryRoleFilter}
              onChange={(e) => setQueryRoleFilter(e.target.value as DocRole | 'all')}
              className="input-dark w-auto py-2 text-xs"
            >
              <option value="all">All Roles</option>
              {(Object.keys(DOC_ROLE_LABELS) as DocRole[]).map((role) => (
                <option key={role} value={role}>
                  {DOC_ROLE_LABELS[role]}
                </option>
              ))}
            </select>
            <button type="submit" disabled={searching} className="btn-primary py-2 text-xs">
              {searching ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : 'Search'}
            </button>
          </form>

          <div className="mt-4 max-h-64 space-y-2.5 overflow-y-auto pr-1">
            {!searchResult ? (
              <p className="text-xs text-slate-500">
                Query your uploaded documents to verify grounded chunk citations before starting an
                interview.
              </p>
            ) : searchResult.hits.length === 0 ? (
              <p className="text-xs text-slate-400">No matching chunks found.</p>
            ) : (
              searchResult.hits.map((hit) => (
                <div
                  key={hit.chunk_id}
                  className="rounded-xl border border-slate-800 bg-surface-950/70 p-3 text-xs"
                >
                  <div className="flex items-center justify-between gap-2 text-[11px] text-slate-400">
                    <span className="truncate font-medium text-slate-200">
                      {hit.file_name} {hit.page_or_section ? `· ${hit.page_or_section}` : ''}
                    </span>
                    <span className="shrink-0 rounded bg-brand-500/15 px-1.5 py-0.5 text-brand-300">
                      {(hit.score * 100).toFixed(0)}%
                    </span>
                  </div>
                  <p className="mt-1.5 line-clamp-3 leading-relaxed text-slate-300">
                    {hit.content}
                  </p>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Saved Documents Library */}
      <div className="panel overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-800/80 px-5 py-3.5">
          <h2 className="text-sm font-semibold text-slate-100">
            Indexed Library ({documents.length})
          </h2>
          {loading && <Loader2 className="h-4 w-4 animate-spin text-slate-400" />}
        </div>

        {documents.length === 0 ? (
          <div className="px-6 py-12 text-center text-sm text-slate-500">
            No documents uploaded yet. Drag a Resume, Job Description, or Study Notes above.
          </div>
        ) : (
          <div className="divide-y divide-slate-800/70">
            {documents.map((doc) => (
              <div key={doc.id} className="px-5 py-4 transition hover:bg-surface-850/50">
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <div className="flex min-w-0 items-center gap-3">
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-surface-800 text-slate-300">
                      <FileText className="h-4 w-4" />
                    </div>
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="truncate text-sm font-medium text-slate-100">
                          {doc.file_name}
                        </span>
                        {doc.status === 'ready' && (
                          <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
                        )}
                      </div>
                      <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-slate-400">
                        <span>{doc.file_ext.toUpperCase()}</span>
                        <span>•</span>
                        <span>{formatBytes(doc.file_size_bytes)}</span>
                        {doc.page_count ? (
                          <>
                            <span>•</span>
                            <span>{doc.page_count} pg</span>
                          </>
                        ) : null}
                        <span>•</span>
                        <span className="text-emerald-300/90">{doc.chunk_count} chunks</span>
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => void toggleChunks(doc.id)}
                      className="rounded-lg border border-slate-700 bg-surface-800 px-2.5 py-1.5 text-[11px] text-slate-200 hover:bg-surface-700"
                    >
                      {expandedDocId === doc.id ? 'Hide Chunks' : 'Chunks'}
                    </button>
                    <button
                      type="button"
                      onClick={() => void reindexDocument(doc.id)}
                      title="Re-parse & re-embed document"
                      className="rounded-lg border border-slate-800 p-2 text-slate-400 hover:bg-surface-800 hover:text-slate-100"
                    >
                      <RefreshCw className="h-3.5 w-3.5" />
                    </button>
                    <select
                      value={doc.doc_role}
                      onChange={(e) => void retagDocument(doc.id, e.target.value as DocRole)}
                      aria-label="Document role"
                      className={`rounded-lg border px-2.5 py-1.5 text-xs font-medium outline-none ${ROLE_BADGE_CLASSES[doc.doc_role]}`}
                    >
                      {(Object.keys(DOC_ROLE_LABELS) as DocRole[]).map((role) => (
                        <option key={role} value={role} className="bg-surface-900 text-slate-100">
                          {DOC_ROLE_LABELS[role]}
                        </option>
                      ))}
                    </select>
                    <button
                      type="button"
                      onClick={() => void deleteDocument(doc.id)}
                      title="Delete document & FAISS vectors"
                      className="rounded-lg border border-slate-800 p-2 text-slate-400 transition hover:border-rose-500/40 hover:bg-rose-500/10 hover:text-rose-300"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>

                {doc.extracted_skills.length > 0 && (
                  <div className="mt-2.5 flex flex-wrap gap-1.5 pl-13">
                    {doc.extracted_skills.slice(0, 12).map((skill) => (
                      <span
                        key={skill}
                        className="rounded-md border border-slate-700/80 bg-surface-950 px-2 py-0.5 text-[10px] text-slate-300"
                      >
                        {skill}
                      </span>
                    ))}
                    {doc.extracted_skills.length > 12 && (
                      <span className="text-[10px] text-slate-500">
                        +{doc.extracted_skills.length - 12} more
                      </span>
                    )}
                  </div>
                )}

                {expandedDocId === doc.id && (
                  <div className="mt-3 rounded-xl border border-slate-800 bg-surface-950/70 p-3">
                    {loadingChunks ? (
                      <div className="flex items-center gap-2 text-xs text-slate-400">
                        <Loader2 className="h-3.5 w-3.5 animate-spin" /> Loading chunks…
                      </div>
                    ) : (
                      <div className="max-h-56 space-y-2 overflow-y-auto pr-1">
                        {chunksPreview.map((ch) => (
                          <div
                            key={ch.id}
                            className="rounded-lg border border-slate-800/80 bg-surface-900/70 p-2.5 text-xs"
                          >
                            <div className="mb-1 flex justify-between text-[10px] text-slate-500">
                              <span>
                                Chunk #{ch.chunk_index} · {ch.page_or_section || 'Section'}
                              </span>
                              <span>
                                ~{ch.token_estimate} tok · vec#{ch.faiss_vector_id ?? '—'}
                              </span>
                            </div>
                            <p className="leading-relaxed text-slate-300">{ch.content}</p>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
