import React, { useEffect, useState } from 'react';
import Editor from '@monaco-editor/react';
import { CheckCircle2, Code2, Loader2, Play, XCircle } from 'lucide-react';
import { Banner } from '@/components/common/ErrorBanner';
import { apiClient } from '@/services/apiClient';
import { useAppStore } from '@/stores/useAppStore';
import { useSessionStore } from '@/stores/useSessionStore';
import type { CodeSubmissionItem, CodingChallenge, CodingLanguage } from '@/types/api';

const LANG_LABELS: Record<CodingLanguage, string> = {
  python: 'Python',
  java: 'Java',
  cpp: 'C++',
  javascript: 'JavaScript',
};

export const CodingView: React.FC = () => {
  const activeSession = useSessionStore((s) => s.activeSession);
  const setActiveTab = useAppStore((s) => s.setActiveTab);

  const [challenges, setChallenges] = useState<CodingChallenge[]>([]);
  const [availability, setAvailability] = useState<Record<CodingLanguage, boolean>>({
    python: true,
    java: false,
    cpp: false,
    javascript: false,
  });
  const [selectedId, setSelectedId] = useState<string>('');
  const [language, setLanguage] = useState<CodingLanguage>('python');
  const [code, setCode] = useState<string>('');
  const [running, setRunning] = useState(false);
  const [submission, setSubmission] = useState<CodeSubmissionItem | null>(null);
  const [error, setError] = useState<string | null>(null);

  const activeChallenge = challenges.find((c) => c.id === selectedId) ?? challenges[0] ?? null;

  useEffect(() => {
    apiClient
      .listChallenges()
      .then((res) => {
        setChallenges(res.challenges);
        setAvailability(res.language_availability);
        if (res.challenges[0]) {
          setSelectedId(res.challenges[0].id);
          setCode(res.challenges[0].starter_code.python || '');
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load challenges.'));
  }, []);

  const handleSelectChallenge = (id: string) => {
    setSelectedId(id);
    const ch = challenges.find((c) => c.id === id);
    if (ch) setCode(ch.starter_code[language] || '');
    setSubmission(null);
  };

  const handleSelectLang = (lang: CodingLanguage) => {
    setLanguage(lang);
    if (activeChallenge) setCode(activeChallenge.starter_code[lang] || '');
    setSubmission(null);
  };

  const handleRunTests = async () => {
    if (!activeSession || !activeChallenge) return;
    setRunning(true);
    setError(null);
    try {
      const res = await apiClient.submitCode(activeSession.id, {
        challenge_id: activeChallenge.id,
        language,
        source_code: code,
      });
      setSubmission(res.submission);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Code execution failed.');
    } finally {
      setRunning(false);
    }
  };

  if (!activeSession) {
    return (
      <div className="panel flex flex-wrap items-center justify-between gap-4 p-8">
        <div>
          <h2 className="text-base font-semibold text-slate-100">No Active Session</h2>
          <p className="mt-1 text-xs text-slate-400">
            Create a session in Setup &amp; Check before running sandboxed coding challenges.
          </p>
        </div>
        <button type="button" onClick={() => setActiveTab('setup')} className="btn-primary text-xs">
          Go to Setup &amp; Check
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {error && <Banner variant="error" message={error} onDismiss={() => setError(null)} />}

      <div className="grid gap-4 xl:grid-cols-12">
        {/* Left: Problem Statement & Results */}
        <div className="space-y-4 xl:col-span-5">
          <div className="panel p-5">
            <div className="flex items-center gap-2">
              <Code2 className="h-4 w-4 text-brand-400" />
              <select
                value={selectedId}
                onChange={(e) => handleSelectChallenge(e.target.value)}
                className="input-dark py-1.5 text-xs font-medium"
              >
                {challenges.map((ch) => (
                  <option key={ch.id} value={ch.id}>
                    {ch.title} ({ch.difficulty})
                  </option>
                ))}
              </select>
            </div>

            {activeChallenge && (
              <>
                <p className="mt-3 text-xs leading-relaxed text-slate-300">
                  {activeChallenge.description}
                </p>
                <div className="mt-3 flex flex-wrap gap-2 text-[11px]">
                  <span className="rounded-md border border-slate-700 bg-surface-950 px-2 py-0.5 text-slate-300">
                    Target: {activeChallenge.expected_complexity}
                  </span>
                  <span className="rounded-md border border-slate-700 bg-surface-950 px-2 py-0.5 text-slate-400">
                    {activeChallenge.total_tests} test cases (incl. hidden)
                  </span>
                </div>
                <div className="mt-4 space-y-2">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    Sample Cases
                  </div>
                  {activeChallenge.sample_tests.map((tc, i) => (
                    <div
                      key={i}
                      className="rounded-lg border border-slate-800 bg-surface-950 p-2.5 font-mono text-[11px] text-slate-300"
                    >
                      <div>
                        <span className="text-slate-500">Input: </span>
                        {tc.input.replace(/\n/g, ' ↵ ')}
                      </div>
                      <div>
                        <span className="text-slate-500">Expected: </span>
                        {tc.expected}
                      </div>
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>

          {submission && (
            <div className="panel space-y-3 p-5">
              <div className="flex items-center justify-between">
                <div>
                  <div className="text-[11px] uppercase text-slate-500">Score</div>
                  <div
                    className={`text-2xl font-bold ${
                      submission.correctness_score === 100
                        ? 'text-emerald-400'
                        : submission.correctness_score > 0
                          ? 'text-amber-300'
                          : 'text-rose-400'
                    }`}
                  >
                    {submission.passed_tests}/{submission.total_tests} ({submission.correctness_score}%)
                  </div>
                </div>
                <div className="text-right text-[11px] text-slate-400">
                  <div>Est. Time: {submission.estimated_complexity || '—'}</div>
                  <div>Runtime: {submission.exec_time_ms} ms</div>
                </div>
              </div>

              {submission.compile_or_runtime_err && (
                <pre className="max-h-36 overflow-auto rounded-lg border border-rose-500/30 bg-rose-500/10 p-2.5 font-mono text-[11px] text-rose-200 whitespace-pre-wrap">
                  {submission.compile_or_runtime_err}
                </pre>
              )}

              <div className="space-y-1.5">
                {submission.test_results.map((tr) => (
                  <div
                    key={tr.case_index}
                    className="flex items-center justify-between rounded-lg border border-slate-800 bg-surface-950 px-3 py-2 text-xs"
                  >
                    <span className="flex items-center gap-2">
                      {tr.passed ? (
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                      ) : (
                        <XCircle className="h-3.5 w-3.5 text-rose-400" />
                      )}
                      Case #{tr.case_index} {tr.hidden ? '(hidden)' : ''}
                    </span>
                    <span className="font-mono text-[11px] text-slate-400">
                      {tr.timed_out ? 'TIMEOUT' : `${tr.exec_time_ms} ms`}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Right: Monaco Editor */}
        <div className="panel flex flex-col overflow-hidden xl:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 px-4 py-2.5">
            <div className="flex flex-wrap items-center gap-1.5">
              {(Object.keys(LANG_LABELS) as CodingLanguage[]).map((lang) => (
                <button
                  key={lang}
                  type="button"
                  onClick={() => handleSelectLang(lang)}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium transition ${
                    language === lang
                      ? 'border-brand-500/50 bg-brand-600/20 text-brand-300'
                      : 'border-slate-800 bg-surface-950 text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      availability[lang] ? 'bg-emerald-400' : 'bg-slate-600'
                    }`}
                  />
                  {LANG_LABELS[lang]}
                </button>
              ))}
            </div>

            <button
              type="button"
              disabled={running || !activeChallenge}
              onClick={() => void handleRunTests()}
              className="btn-primary py-1.5 text-xs"
            >
              {running ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
              Run &amp; Grade Tests
            </button>
          </div>

          <div className="h-[520px] w-full bg-[#1e1e1e]">
            <Editor
              height="100%"
              language={language === 'cpp' ? 'cpp' : language}
              theme="vs-dark"
              value={code}
              onChange={(val) => setCode(val ?? '')}
              options={{
                fontSize: 13,
                minimap: { enabled: false },
                automaticLayout: true,
                scrollBeyondLastLine: false,
                wordWrap: 'on',
              }}
            />
          </div>
        </div>
      </div>
    </div>
  );
};
