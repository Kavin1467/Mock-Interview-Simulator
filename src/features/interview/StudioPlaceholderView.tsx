import React, { useEffect, useRef, useState } from 'react';
import {
  CheckCircle2,
  Eye,
  Loader2,
  Mic,
  Play,
  Send,
  SlidersHorizontal,
  Sparkles,
  Square,
  Volume2,
} from 'lucide-react';
import { Banner } from '@/components/common/ErrorBanner';
import { BehaviorNudgeBar } from '@/components/nudges/BehaviorNudgeBar';
import { apiClient } from '@/services/apiClient';
import { speakTestPhrase } from '@/services/deviceService';
import { useAppStore } from '@/stores/useAppStore';
import { useSessionStore } from '@/stores/useSessionStore';
import { useTelemetryStore } from '@/stores/useTelemetryStore';
import {
  MODE_LABELS,
  type InterviewQuestionItem,
  type InterviewResponseItem,
} from '@/types/api';

export const StudioPlaceholderView: React.FC = () => {
  const activeSession = useSessionStore((s) => s.activeSession);
  const { setActiveTab, cameraEnabled, voiceEnabled } = useAppStore();
  const { running, startTracking, stopTracking } = useTelemetryStore();

  const [questions, setQuestions] = useState<InterviewQuestionItem[]>([]);
  const [currentIdx, setCurrentIdx] = useState(0);
  const [answerText, setAnswerText] = useState('');
  const [loadingQs, setLoadingQs] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [audioDuration, setAudioDuration] = useState(0);
  const [pauseRatio, setPauseRatio] = useState(0);
  const [inputMode, setInputMode] = useState<'voice' | 'text'>('text');
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const recordStartRef = useRef<number>(0);

  const currentQuestion = questions[currentIdx] ?? null;
  const currentResponse: InterviewResponseItem | null = currentQuestion?.response ?? null;

  useEffect(() => {
    if (!activeSession) {
      setQuestions([]);
      return;
    }
    setLoadingQs(true);
    setError(null);
    apiClient
      .listQuestions(activeSession.id)
      .then((res) => {
        setQuestions(res.questions);
        setCurrentIdx(0);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load questions.'))
      .finally(() => setLoadingQs(false));
  }, [activeSession]);

  const handleGenerateQuestions = async () => {
    if (!activeSession) return;
    setLoadingQs(true);
    setError(null);
    try {
      const res = await apiClient.generateQuestions(activeSession.id, 5);
      setQuestions(res.questions);
      setCurrentIdx(0);
      setNotice('Personalized questions generated and saved locally.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not generate questions.');
    } finally {
      setLoadingQs(false);
    }
  };

  const handleReadAloud = async () => {
    if (!currentQuestion) return;
    try {
      const res = await apiClient.speakText(currentQuestion.prompt_text);
      if (!res.available) {
        await speakTestPhrase(currentQuestion.prompt_text);
      }
    } catch {
      void speakTestPhrase(currentQuestion.prompt_text).catch(() => {});
    }
  };

  const startRecording = async () => {
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream);
      chunksRef.current = [];
      recordStartRef.current = Date.now();
      mr.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      mr.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const durationSec = Math.max(0.5, (Date.now() - recordStartRef.current) / 1000);
        setAudioDuration(durationSec);
        setInputMode('voice');
        const blob = new Blob(chunksRef.current, { type: mr.mimeType || 'audio/webm' });
        setTranscribing(true);
        try {
          const result = await apiClient.transcribeAudio(blob, 'answer.webm');
          setAnswerText((prev) => (prev ? `${prev} ${result.transcript}` : result.transcript));
          setPauseRatio(result.pause_ratio || 0);
          setNotice(`Transcribed locally (${result.duration_sec.toFixed(1)}s). Review & submit.`);
        } catch (err) {
          setError(
            err instanceof Error
              ? err.message
              : 'Whisper model not downloaded yet — type your answer below.',
          );
        } finally {
          setTranscribing(false);
        }
      };
      mediaRecorderRef.current = mr;
      mr.start();
      setRecording(true);
    } catch {
      setError('Microphone unavailable. Please type your answer below.');
    }
  };

  const stopRecording = () => {
    mediaRecorderRef.current?.stop();
    mediaRecorderRef.current = null;
    setRecording(false);
  };

  const handleSubmitAnswer = async () => {
    if (!activeSession || !currentQuestion || !answerText.trim()) return;
    setSubmitting(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiClient.submitAnswer(activeSession.id, {
        question_id: currentQuestion.id,
        transcript_text: answerText.trim(),
        input_mode: inputMode,
        audio_duration_sec: audioDuration,
        pause_ratio: pauseRatio,
      });

      setQuestions((prev) => {
        const updated = prev.map((q) =>
          q.id === currentQuestion.id ? { ...q, response: res.response } : q,
        );
        if (res.follow_up_question) {
          const insertAt = updated.findIndex((q) => q.id === currentQuestion.id) + 1;
          updated.splice(insertAt, 0, { ...res.follow_up_question, response: null });
        }
        return updated;
      });
      setAnswerText('');
      setAudioDuration(0);
      setPauseRatio(0);
      setInputMode('text');
      if (res.follow_up_question) {
        setNotice('Adaptive follow-up question added based on your answer!');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Evaluation failed.');
    } finally {
      setSubmitting(false);
    }
  };

  if (!activeSession) {
    return (
      <div className="panel flex flex-wrap items-center justify-between gap-4 p-8">
        <div>
          <h2 className="text-base font-semibold text-slate-100">No Active Interview Session</h2>
          <p className="mt-1 text-xs text-slate-400">
            Configure your camera/mic and create a session in Setup &amp; Check to begin the
            spoken Q&amp;A interview.
          </p>
        </div>
        <button type="button" onClick={() => setActiveTab('setup')} className="btn-primary text-xs">
          <SlidersHorizontal className="h-3.5 w-3.5" />
          Go to Setup &amp; Check
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {error && <Banner variant="error" message={error} onDismiss={() => setError(null)} />}
      {notice && <Banner variant="success" message={notice} onDismiss={() => setNotice(null)} />}

      {/* Session & Live Behavior Header */}
      <div className="panel p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-100">{activeSession.title}</h2>
            <p className="text-xs text-slate-400">
              {MODE_LABELS[activeSession.mode]} · {activeSession.target_role} ·{' '}
              <span className="capitalize">{activeSession.difficulty}</span>
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={!cameraEnabled && !running}
              onClick={() => void (running ? stopTracking() : startTracking(activeSession.id))}
              className={running ? 'btn-secondary py-1.5 text-xs' : 'btn-primary py-1.5 text-xs'}
            >
              {running ? <Square className="h-3 w-3" /> : <Eye className="h-3 w-3" />}
              {running ? 'Stop Cam AI' : 'Start Cam AI'}
            </button>
            {questions.length === 0 && (
              <button
                type="button"
                disabled={loadingQs}
                onClick={() => void handleGenerateQuestions()}
                className="btn-primary py-1.5 text-xs"
              >
                <Sparkles className="h-3.5 w-3.5" />
                {loadingQs ? 'Generating…' : 'Generate Questions'}
              </button>
            )}
          </div>
        </div>
        <div className="mt-3">
          <BehaviorNudgeBar />
        </div>
      </div>

      {/* Empty state before question generation */}
      {questions.length === 0 ? (
        <div className="panel flex flex-col items-center justify-center px-6 py-16 text-center">
          <Sparkles className="h-10 w-10 text-brand-400" />
          <h3 className="mt-3 text-base font-semibold text-slate-100">Ready to Start Q&amp;A</h3>
          <p className="mt-1 max-w-md text-xs text-slate-400">
            Generate personalized interview questions grounded in your uploaded documents and role
            settings, complete with live captions, TTS narration, and instant AES evaluation.
          </p>
          <button
            type="button"
            disabled={loadingQs}
            onClick={() => void handleGenerateQuestions()}
            className="btn-primary mt-5"
          >
            {loadingQs ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
            Start Interview Round
          </button>
        </div>
      ) : (
        <div className="grid gap-5 xl:grid-cols-12">
          {/* Question Navigator */}
          <div className="panel space-y-1.5 p-3 xl:col-span-3">
            <div className="px-2 py-1 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Questions ({questions.length})
            </div>
            {questions.map((q, idx) => (
              <button
                key={q.id}
                type="button"
                onClick={() => {
                  setCurrentIdx(idx);
                  setAnswerText('');
                }}
                className={`flex w-full items-start gap-2 rounded-xl px-3 py-2.5 text-left text-xs transition ${
                  idx === currentIdx
                    ? 'bg-brand-600/15 text-brand-300 ring-1 ring-brand-500/30'
                    : 'text-slate-300 hover:bg-surface-800'
                }`}
              >
                <span className="mt-0.5 shrink-0 font-mono text-[11px] text-slate-500">
                  {idx + 1}.
                </span>
                <span className="min-w-0 flex-1">
                  <span className="line-clamp-2">{q.prompt_text}</span>
                  <span className="mt-1 flex items-center gap-1.5 text-[10px] capitalize text-slate-500">
                    {q.question_type.replace('_', ' ')}
                    {q.response && <CheckCircle2 className="h-3 w-3 text-emerald-400" />}
                  </span>
                </span>
              </button>
            ))}
          </div>

          {/* Active Question & Evaluation Panel */}
          {currentQuestion && (
            <div className="space-y-4 xl:col-span-9">
              <div className="panel p-6">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-[11px]">
                    <span className="rounded-full border border-brand-500/30 bg-brand-500/10 px-2.5 py-0.5 capitalize text-brand-300">
                      {currentQuestion.question_type.replace('_', ' ')}
                    </span>
                    {currentQuestion.source_label && (
                      <span className="rounded-full border border-slate-700 bg-surface-950 px-2.5 py-0.5 text-slate-400">
                        {currentQuestion.source_label}
                      </span>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => void handleReadAloud()}
                    className="btn-secondary py-1.5 text-xs"
                  >
                    <Volume2 className="h-3.5 w-3.5" />
                    Read Aloud
                  </button>
                </div>

                {/* Live Closed Caption Prompt */}
                <p className="mt-4 text-lg font-medium leading-relaxed text-slate-100">
                  {currentQuestion.prompt_text}
                </p>

                {!currentResponse ? (
                  <div className="mt-5 space-y-3">
                    <textarea
                      rows={5}
                      value={answerText}
                      onChange={(e) => {
                        setAnswerText(e.target.value);
                        if (!recording) setInputMode('text');
                      }}
                      placeholder="Speak using the microphone button or type your answer here…"
                      className="input-dark resize-y text-sm"
                    />
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="flex items-center gap-2">
                        {voiceEnabled && (
                          <button
                            type="button"
                            disabled={transcribing}
                            onClick={() => (recording ? stopRecording() : void startRecording())}
                            className={recording ? 'btn-secondary border-rose-500/50 text-rose-300' : 'btn-secondary'}
                          >
                            {transcribing ? (
                              <Loader2 className="h-4 w-4 animate-spin" />
                            ) : (
                              <Mic className={`h-4 w-4 ${recording ? 'animate-pulse text-rose-400' : ''}`} />
                            )}
                            {transcribing
                              ? 'Transcribing…'
                              : recording
                                ? 'Stop Recording'
                                : 'Record Voice Answer'}
                          </button>
                        )}
                        <span className="text-[11px] text-slate-500">
                          {answerText.trim() ? `${answerText.trim().split(/\s+/).length} words` : 'Ready'}
                        </span>
                      </div>

                      <button
                        type="button"
                        disabled={submitting || !answerText.trim()}
                        onClick={() => void handleSubmitAnswer()}
                        className="btn-primary"
                      >
                        {submitting ? (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        ) : (
                          <Send className="h-4 w-4" />
                        )}
                        Evaluate Answer
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="mt-5 space-y-4">
                    <div className="grid gap-3 sm:grid-cols-4">
                      <div className="rounded-xl border border-slate-800 bg-surface-950 p-3">
                        <div className="text-[10px] uppercase text-slate-500">Technical AES</div>
                        <div className="mt-1 text-xl font-bold text-indigo-300">
                          {currentResponse.technical_score}
                        </div>
                      </div>
                      <div className="rounded-xl border border-slate-800 bg-surface-950 p-3">
                        <div className="text-[10px] uppercase text-slate-500">Communication</div>
                        <div className="mt-1 text-xl font-bold text-emerald-300">
                          {currentResponse.communication_score}
                        </div>
                      </div>
                      <div className="rounded-xl border border-slate-800 bg-surface-950 p-3">
                        <div className="text-[10px] uppercase text-slate-500">Pace (WPM)</div>
                        <div className="mt-1 text-xl font-bold text-slate-100">
                          {currentResponse.wpm > 0 ? Math.round(currentResponse.wpm) : 'Typed'}
                        </div>
                      </div>
                      <div className="rounded-xl border border-slate-800 bg-surface-950 p-3">
                        <div className="text-[10px] uppercase text-slate-500">Fillers</div>
                        <div className="mt-1 text-xl font-bold text-amber-300">
                          {currentResponse.filler_count}
                        </div>
                      </div>
                    </div>

                    {/* Annotated Transcript */}
                    <div className="rounded-xl border border-slate-800 bg-surface-950/70 p-4">
                      <div className="mb-2 flex items-center justify-between text-[11px] text-slate-400">
                        <span className="font-medium text-slate-200">Annotated Transcript</span>
                        <span className="flex gap-3">
                          <span className="text-emerald-300">■ Keywords</span>
                          <span className="text-amber-300">■ Fillers</span>
                        </span>
                      </div>
                      <p className="text-sm leading-relaxed text-slate-200">
                        {currentResponse.annotated_tokens.map((tok, i) =>
                          tok.kind === 'filler' ? (
                            <mark
                              key={i}
                              className="rounded bg-amber-500/25 px-1 text-amber-200"
                            >
                              {tok.text}
                            </mark>
                          ) : tok.kind === 'keyword' ? (
                            <mark
                              key={i}
                              className="rounded bg-emerald-500/25 px-1 text-emerald-200"
                            >
                              {tok.text}
                            </mark>
                          ) : (
                            <span key={i}>{tok.text}</span>
                          ),
                        )}
                      </p>
                    </div>

                    {/* STAR Breakdown for Behavioral */}
                    {currentQuestion.question_type === 'behavioral' && (
                      <div className="flex flex-wrap items-center gap-2 text-xs">
                        <span className="text-slate-400">STAR Structure:</span>
                        {(['S', 'T', 'A', 'R'] as const).map((k) => (
                          <span
                            key={k}
                            className={`rounded-md border px-2 py-0.5 font-medium ${
                              currentResponse.star_breakdown[k]
                                ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                                : 'border-slate-700 bg-surface-950 text-slate-500'
                            }`}
                          >
                            {k}
                          </span>
                        ))}
                      </div>
                    )}

                    <div className="rounded-xl border border-indigo-500/20 bg-indigo-500/5 p-3.5 text-xs leading-relaxed text-slate-200">
                      <span className="font-semibold text-indigo-300">Feedback: </span>
                      {currentResponse.feedback_summary}
                    </div>

                    {currentIdx < questions.length - 1 && (
                      <div className="flex justify-end">
                        <button
                          type="button"
                          onClick={() => setCurrentIdx((i) => Math.min(questions.length - 1, i + 1))}
                          className="btn-primary text-xs"
                        >
                          Next Question →
                        </button>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
