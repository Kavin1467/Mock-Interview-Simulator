import React, { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, Clock, HelpCircle, Play, XCircle } from 'lucide-react';
import { Banner } from '@/components/common/ErrorBanner';
import { apiClient } from '@/services/apiClient';
import { useAppStore } from '@/stores/useAppStore';
import { useSessionStore } from '@/stores/useSessionStore';
import type { QuizQuestionItem, QuizSummary } from '@/types/api';

export const QuizView: React.FC = () => {
  const activeSession = useSessionStore((s) => s.activeSession);
  const setActiveTab = useAppStore((s) => s.setActiveTab);

  const [questions, setQuestions] = useState<QuizQuestionItem[]>([]);
  const [summary, setSummary] = useState<QuizSummary>({ total: 0, answered: 0, correct: 0, accuracy_pct: null });
  const [currentIdx, setCurrentIdx] = useState(0);
  const [timeLeft, setTimeLeft] = useState(30);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const current = questions[currentIdx] ?? null;

  useEffect(() => {
    if (!activeSession) return;
    setLoading(true);
    apiClient
      .getQuiz(activeSession.id)
      .then((res) => {
        setQuestions(res.questions);
        setSummary(res.summary);
        setCurrentIdx(0);
        if (res.questions[0]) setTimeLeft(res.questions[0].time_limit_sec);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load quiz.'))
      .finally(() => setLoading(false));
  }, [activeSession]);

  const submitAnswer = useCallback(
    async (optionIdx: number | null, timedOut = false) => {
      if (!activeSession || !current || current.answered) return;
      const elapsedMs = Math.max(0, (current.time_limit_sec - timeLeft) * 1000);
      try {
        const res = await apiClient.answerQuiz(activeSession.id, {
          attempt_id: current.id,
          selected_option_index: optionIdx,
          timed_out: timedOut,
          time_taken_ms: elapsedMs,
        });
        setQuestions((prev) => prev.map((q) => (q.id === current.id ? res.attempt : q)));
        setSummary(res.summary);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to submit quiz answer.');
      }
    },
    [activeSession, current, timeLeft],
  );

  // Countdown timer for active unanswered MCQ
  useEffect(() => {
    if (!current || current.answered) return;
    if (timeLeft <= 0) {
      void submitAnswer(null, true);
      return;
    }
    const timer = window.setTimeout(() => setTimeLeft((t) => t - 1), 1000);
    return () => window.clearTimeout(timer);
  }, [current, timeLeft, submitAnswer]);

  const handleGenerate = async () => {
    if (!activeSession) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.generateQuiz(activeSession.id, 5, 30);
      setQuestions(res.questions);
      setSummary(res.summary);
      setCurrentIdx(0);
      if (res.questions[0]) setTimeLeft(res.questions[0].time_limit_sec);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not generate quiz.');
    } finally {
      setLoading(false);
    }
  };

  if (!activeSession) {
    return (
      <div className="panel flex flex-wrap items-center justify-between gap-4 p-8">
        <div>
          <h2 className="text-base font-semibold text-slate-100">No Active Session</h2>
          <p className="mt-1 text-xs text-slate-400">
            Create a session in Setup &amp; Check to start a timed technical quiz.
          </p>
        </div>
        <button type="button" onClick={() => setActiveTab('setup')} className="btn-primary text-xs">
          Go to Setup &amp; Check
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {error && <Banner variant="error" message={error} onDismiss={() => setError(null)} />}

      <div className="panel flex flex-wrap items-center justify-between gap-4 p-4">
        <div className="flex items-center gap-3">
          <HelpCircle className="h-5 w-5 text-brand-400" />
          <div>
            <h2 className="text-sm font-semibold text-slate-100">
              Timed Technical Quiz · {activeSession.target_role}
            </h2>
            <p className="text-xs text-slate-400">
              Answered {summary.answered}/{summary.total} · Accuracy:{' '}
              <span className="text-emerald-300">
                {summary.accuracy_pct !== null ? `${summary.accuracy_pct}%` : '—'}
              </span>
            </p>
          </div>
        </div>
        {questions.length === 0 && (
          <button
            type="button"
            disabled={loading}
            onClick={() => void handleGenerate()}
            className="btn-primary text-xs"
          >
            <Play className="h-3.5 w-3.5" />
            Start 5-Question Quiz
          </button>
        )}
      </div>

      {questions.length > 0 && current && (
        <div className="panel p-6">
          <div className="flex items-center justify-between text-xs">
            <div className="flex items-center gap-2">
              <span className="font-mono text-slate-400">
                Q{currentIdx + 1} / {questions.length}
              </span>
              {current.topic_tag && (
                <span className="rounded-full border border-brand-500/30 bg-brand-500/10 px-2.5 py-0.5 text-[11px] text-brand-300">
                  {current.topic_tag}
                </span>
              )}
            </div>
            <div
              className={`inline-flex items-center gap-1.5 font-mono font-semibold ${
                current.answered
                  ? 'text-slate-400'
                  : timeLeft <= 8
                    ? 'text-rose-400'
                    : 'text-amber-300'
              }`}
            >
              <Clock className="h-3.5 w-3.5" />
              {current.answered ? 'Answered' : `${timeLeft}s`}
            </div>
          </div>

          {!current.answered && (
            <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-surface-950">
              <div
                className={`h-full transition-all duration-1000 ${
                  timeLeft <= 8 ? 'bg-rose-400' : 'bg-brand-500'
                }`}
                style={{ width: `${(timeLeft / current.time_limit_sec) * 100}%` }}
              />
            </div>
          )}

          <h3 className="mt-5 text-base font-medium leading-relaxed text-slate-100">
            {current.question_text}
          </h3>

          <div className="mt-5 space-y-2.5">
            {current.options.map((opt, idx) => {
              const isSelected = current.selected_option_index === idx;
              const isCorrectOpt = current.answered && current.correct_option_index === idx;
              const isWrongSelected = current.answered && isSelected && !current.is_correct;

              let cls =
                'border-slate-800 bg-surface-950 text-slate-200 hover:border-brand-500/50 hover:bg-surface-850';
              if (isCorrectOpt) {
                cls = 'border-emerald-500/50 bg-emerald-500/10 text-emerald-200';
              } else if (isWrongSelected) {
                cls = 'border-rose-500/50 bg-rose-500/10 text-rose-200';
              }

              return (
                <button
                  key={idx}
                  type="button"
                  disabled={current.answered}
                  onClick={() => void submitAnswer(idx, false)}
                  className={`flex w-full items-center justify-between rounded-xl border px-4 py-3 text-left text-sm transition ${cls}`}
                >
                  <span>
                    <span className="mr-2 font-mono text-xs text-slate-500">
                      {String.fromCharCode(65 + idx)}.
                    </span>
                    {opt}
                  </span>
                  {isCorrectOpt && <CheckCircle2 className="h-4 w-4 text-emerald-400" />}
                  {isWrongSelected && <XCircle className="h-4 w-4 text-rose-400" />}
                </button>
              );
            })}
          </div>

          {current.answered && (
            <div className="mt-5 space-y-3">
              <div className="rounded-xl border border-indigo-500/20 bg-indigo-500/5 p-3.5 text-xs leading-relaxed text-slate-200">
                <span className="font-semibold text-indigo-300">
                  {current.timed_out
                    ? "Time's up — Explanation: "
                    : current.is_correct
                      ? 'Correct! '
                      : 'Not quite — Explanation: '}
                </span>
                {current.explanation}
              </div>
              <div className="flex justify-end gap-2">
                {currentIdx < questions.length - 1 ? (
                  <button
                    type="button"
                    onClick={() => {
                      const next = currentIdx + 1;
                      setCurrentIdx(next);
                      if (!questions[next].answered) setTimeLeft(questions[next].time_limit_sec);
                    }}
                    className="btn-primary text-xs"
                  >
                    Next Question →
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => setActiveTab('coding')}
                    className="btn-primary text-xs"
                  >
                    Continue to Coding Challenge →
                  </button>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
