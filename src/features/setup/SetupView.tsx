import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Camera,
  Mic,
  Play,
  RefreshCw,
  Volume2,
  VideoOff,
  ArrowRight,
  Square,
} from 'lucide-react';
import { Banner } from '@/components/common/ErrorBanner';
import {
  formatDeviceError,
  listMediaDevices,
  speakTestPhrase,
  type MediaDeviceLists,
} from '@/services/deviceService';
import { useAppStore } from '@/stores/useAppStore';
import { useDocumentStore } from '@/stores/useDocumentStore';
import { useSessionStore } from '@/stores/useSessionStore';
import {
  MODE_LABELS,
  TARGET_ROLES,
  type Difficulty,
  type InterviewMode,
} from '@/types/api';

export const SetupView: React.FC = () => {
  const {
    sidecar,
    cameraEnabled,
    voiceEnabled,
    setCameraEnabled,
    setVoiceEnabled,
    consentAcceptedAt,
    setActiveTab,
  } = useAppStore();
  const { documents, fetchDocuments } = useDocumentStore();
  const createSession = useSessionStore((s) => s.createSession);

  // Device lists & errors
  const [devices, setDevices] = useState<MediaDeviceLists>({ audioInputs: [], videoInputs: [] });
  const [selectedMicId, setSelectedMicId] = useState<string>('');
  const [selectedCamId, setSelectedCamId] = useState<string>('');
  const [camActive, setCamActive] = useState(false);
  const [camError, setCamError] = useState<string | null>(null);
  const [micActive, setMicActive] = useState(false);
  const [micLevel, setMicLevel] = useState(0);
  const [micError, setMicError] = useState<string | null>(null);
  const [ttsStatus, setTtsStatus] = useState<string | null>(null);
  const [ttsSpeaking, setTtsSpeaking] = useState(false);

  // Interview configuration
  const [mode, setMode] = useState<InterviewMode>('general_role');
  const [targetRole, setTargetRole] = useState<string>(TARGET_ROLES[0]);
  const [difficulty, setDifficulty] = useState<Difficulty>('intermediate');
  const [title, setTitle] = useState<string>('Software Developer Mock #1');
  const [resumeDocId, setResumeDocId] = useState<string>('');
  const [jdDocId, setJdDocId] = useState<string>('');
  const [selectedNoteIds, setSelectedNoteIds] = useState<string[]>([]);
  const [creating, setCreating] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  // Refs for cleanup
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const camStreamRef = useRef<MediaStream | null>(null);
  const micStreamRef = useRef<MediaStream | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const rafRef = useRef<number | null>(null);

  const resumes = documents.filter((d) => d.doc_role === 'resume');
  const jds = documents.filter((d) => d.doc_role === 'job_description');
  const notes = documents.filter(
    (d) => d.doc_role === 'study_notes' || d.doc_role === 'project_report',
  );

  const refreshDevices = useCallback(async () => {
    try {
      const list = await listMediaDevices();
      setDevices(list);
      if (!selectedMicId && list.audioInputs[0]?.deviceId) {
        setSelectedMicId(list.audioInputs[0].deviceId);
      }
      if (!selectedCamId && list.videoInputs[0]?.deviceId) {
        setSelectedCamId(list.videoInputs[0].deviceId);
      }
    } catch {
      // Ignore enumerate failures until permission is granted
    }
  }, [selectedMicId, selectedCamId]);

  const stopCamera = useCallback(() => {
    camStreamRef.current?.getTracks().forEach((t) => t.stop());
    camStreamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    setCamActive(false);
  }, []);

  const stopMic = useCallback(() => {
    if (rafRef.current) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    micStreamRef.current?.getTracks().forEach((t) => t.stop());
    micStreamRef.current = null;
    if (audioCtxRef.current) {
      void audioCtxRef.current.close();
      audioCtxRef.current = null;
    }
    setMicActive(false);
    setMicLevel(0);
  }, []);

  useEffect(() => {
    void refreshDevices();
    if (sidecar.state === 'ready') {
      void fetchDocuments();
    }
    return () => {
      stopCamera();
      stopMic();
    };
  }, [sidecar.state, fetchDocuments, refreshDevices, stopCamera, stopMic]);

  useEffect(() => {
    if (!cameraEnabled) stopCamera();
  }, [cameraEnabled, stopCamera]);

  const startCamera = async () => {
    setCamError(null);
    stopCamera();
    if (!navigator.mediaDevices?.getUserMedia) {
      setCamError('Webcam API is unavailable in this environment.');
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: selectedCamId ? { deviceId: { exact: selectedCamId } } : true,
        audio: false,
      });
      camStreamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      setCamActive(true);
      void refreshDevices();
    } catch (err) {
      setCamError(formatDeviceError(err, 'camera'));
    }
  };

  const startMic = async () => {
    setMicError(null);
    stopMic();
    if (!navigator.mediaDevices?.getUserMedia) {
      setMicError('Microphone API is unavailable in this environment.');
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: selectedMicId ? { deviceId: { exact: selectedMicId } } : true,
        video: false,
      });
      micStreamRef.current = stream;

      const ctx = new AudioContext();
      audioCtxRef.current = ctx;
      const source = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      source.connect(analyser);

      const data = new Uint8Array(analyser.frequencyBinCount);
      const tick = () => {
        analyser.getByteFrequencyData(data);
        const avg = data.reduce((sum, v) => sum + v, 0) / data.length;
        setMicLevel(Math.min(100, Math.round((avg / 140) * 100)));
        rafRef.current = requestAnimationFrame(tick);
      };
      setMicActive(true);
      tick();
      void refreshDevices();
    } catch (err) {
      setMicError(formatDeviceError(err, 'microphone'));
    }
  };

  const testSpeaker = async () => {
    setTtsStatus(null);
    setTtsSpeaking(true);
    try {
      await speakTestPhrase(
        'Welcome to your mock interview. When you are ready, please introduce yourself.',
      );
      setTtsStatus('Speaker check completed cleanly.');
    } catch (err) {
      setTtsStatus(err instanceof Error ? err.message : 'Speaker test failed.');
    } finally {
      setTtsSpeaking(false);
    }
  };

  const toggleNoteSelection = (id: string) => {
    setSelectedNoteIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
    );
  };

  const handleLaunchSession = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    if (sidecar.state !== 'ready') {
      setFormError('Wait for the local Python AI engine to report Ready before starting.');
      return;
    }
    if (!title.trim()) {
      setFormError('Please enter a session title.');
      return;
    }

    setCreating(true);
    try {
      await createSession({
        title: title.trim(),
        mode,
        target_role: targetRole,
        difficulty,
        resume_doc_id: mode === 'resume_jd' ? resumeDocId || null : null,
        jd_doc_id: mode === 'resume_jd' ? jdDocId || null : null,
        notes_doc_ids: mode === 'notes_drill' ? selectedNoteIds : [],
        camera_enabled: cameraEnabled,
        voice_enabled: voiceEnabled,
        consent_accepted_at: consentAcceptedAt,
      });
      stopCamera();
      stopMic();
      setActiveTab('studio');
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Failed to create interview session.');
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="grid gap-6 xl:grid-cols-5">
      {/* Left: Hardware Diagnostics (3 cols) */}
      <div className="space-y-5 xl:col-span-3">
        <div className="panel p-5">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <Camera className="h-4 w-4 text-brand-400" />
              <h2 className="text-sm font-semibold text-slate-100">Webcam Preview</h2>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => void refreshDevices()}
                className="rounded-lg border border-slate-800 p-1.5 text-slate-400 hover:text-slate-100"
                title="Refresh connected devices"
              >
                <RefreshCw className="h-3.5 w-3.5" />
              </button>
              <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-300">
                <input
                  type="checkbox"
                  checked={cameraEnabled}
                  onChange={(e) => setCameraEnabled(e.target.checked)}
                  className="h-3.5 w-3.5 accent-brand-500"
                />
                Use Camera
              </label>
            </div>
          </div>

          {camError && (
            <div className="mt-3">
              <Banner variant="warning" message={camError} onDismiss={() => setCamError(null)} />
            </div>
          )}

          <div className="relative mt-4 aspect-video overflow-hidden rounded-xl border border-slate-800 bg-surface-950">
            <video
              ref={videoRef}
              muted
              playsInline
              className={`h-full w-full scale-x-[-1] object-cover ${camActive && cameraEnabled ? 'block' : 'hidden'}`}
            />
            {(!camActive || !cameraEnabled) && (
              <div className="flex h-full flex-col items-center justify-center px-6 text-center">
                {cameraEnabled ? (
                  <>
                    <Camera className="h-8 w-8 text-slate-600" />
                    <p className="mt-2 text-xs text-slate-400">
                      Preview runs locally in RAM. Nothing is recorded.
                    </p>
                  </>
                ) : (
                  <>
                    <VideoOff className="h-8 w-8 text-amber-400/80" />
                    <p className="mt-2 text-xs text-amber-200">
                      Camera Optional / Text-Only fallback is active.
                    </p>
                  </>
                )}
              </div>
            )}
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-2.5">
            <select
              value={selectedCamId}
              onChange={(e) => setSelectedCamId(e.target.value)}
              disabled={!cameraEnabled}
              className="input-dark flex-1 min-w-[180px] py-2 text-xs"
            >
              {devices.videoInputs.length === 0 ? (
                <option value="">Default Webcam</option>
              ) : (
                devices.videoInputs.map((d, i) => (
                  <option key={d.deviceId || i} value={d.deviceId}>
                    {d.label || `Camera ${i + 1}`}
                  </option>
                ))
              )}
            </select>
            {camActive ? (
              <button type="button" onClick={stopCamera} className="btn-secondary py-2 text-xs">
                <Square className="h-3.5 w-3.5" />
                Stop Preview
              </button>
            ) : (
              <button
                type="button"
                disabled={!cameraEnabled}
                onClick={() => void startCamera()}
                className="btn-primary py-2 text-xs"
              >
                <Play className="h-3.5 w-3.5" />
                Start Preview
              </button>
            )}
          </div>
        </div>

        {/* Mic + Speaker Row */}
        <div className="grid gap-5 md:grid-cols-2">
          <div className="panel p-5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Mic className="h-4 w-4 text-brand-400" />
                <h2 className="text-sm font-semibold text-slate-100">Microphone Level</h2>
              </div>
              <label className="flex cursor-pointer items-center gap-1.5 text-xs text-slate-300">
                <input
                  type="checkbox"
                  checked={voiceEnabled}
                  onChange={(e) => setVoiceEnabled(e.target.checked)}
                  className="h-3.5 w-3.5 accent-brand-500"
                />
                Voice On
              </label>
            </div>

            {micError && (
              <div className="mt-3">
                <Banner variant="warning" message={micError} onDismiss={() => setMicError(null)} />
              </div>
            )}

            <div className="mt-4 h-3 overflow-hidden rounded-full bg-surface-950 ring-1 ring-slate-800">
              <div
                className={`h-full rounded-full transition-all duration-75 ${
                  micLevel > 75 ? 'bg-amber-400' : 'bg-emerald-400'
                }`}
                style={{ width: `${micLevel}%` }}
              />
            </div>
            <div className="mt-1.5 flex justify-between text-[11px] text-slate-500">
              <span>{micActive ? 'Listening… speak normally' : 'Inactive'}</span>
              <span>{micLevel}%</span>
            </div>

            <div className="mt-3 space-y-2">
              <select
                value={selectedMicId}
                onChange={(e) => setSelectedMicId(e.target.value)}
                className="input-dark py-2 text-xs"
              >
                {devices.audioInputs.length === 0 ? (
                  <option value="">Default Microphone</option>
                ) : (
                  devices.audioInputs.map((d, i) => (
                    <option key={d.deviceId || i} value={d.deviceId}>
                      {d.label || `Microphone ${i + 1}`}
                    </option>
                  ))
                )}
              </select>
              <button
                type="button"
                onClick={micActive ? stopMic : () => void startMic()}
                className={`${micActive ? 'btn-secondary' : 'btn-primary'} w-full py-2 text-xs`}
              >
                {micActive ? 'Stop Mic Test' : 'Test Microphone'}
              </button>
            </div>
          </div>

          <div className="panel flex flex-col justify-between p-5">
            <div>
              <div className="flex items-center gap-2">
                <Volume2 className="h-4 w-4 text-brand-400" />
                <h2 className="text-sm font-semibold text-slate-100">Speaker &amp; TTS Test</h2>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-slate-400">
                Verifies your Windows output device with a sample interviewer prompt. Phase 4 adds
                local SAPI5 <code>pyttsx3</code> narration from the Python sidecar.
              </p>
              {ttsStatus && <p className="mt-3 text-xs text-emerald-300">{ttsStatus}</p>}
            </div>

            <button
              type="button"
              disabled={ttsSpeaking}
              onClick={() => void testSpeaker()}
              className="btn-secondary mt-4 w-full py-2 text-xs"
            >
              <Volume2 className="h-3.5 w-3.5" />
              {ttsSpeaking ? 'Playing Prompt…' : 'Play Voice Sample'}
            </button>
          </div>
        </div>
      </div>

      {/* Right: Interview Mode & Session Config (2 cols) */}
      <form onSubmit={handleLaunchSession} className="panel flex flex-col gap-5 p-6 xl:col-span-2">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">Configure Interview Session</h2>
          <p className="mt-0.5 text-xs text-slate-400">
            Creates a persisted SQLite session ready for the multimodal interview rounds.
          </p>
        </div>

        {formError && (
          <Banner variant="error" message={formError} onDismiss={() => setFormError(null)} />
        )}

        <div>
          <label className="mb-1.5 block text-xs font-medium text-slate-300">Session Title</label>
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g., Backend Engineer Round #1"
            className="input-dark"
          />
        </div>

        <div>
          <label className="mb-1.5 block text-xs font-medium text-slate-300">Interview Mode</label>
          <div className="space-y-2">
            {(Object.keys(MODE_LABELS) as InterviewMode[]).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setMode(m)}
                className={`w-full rounded-xl border px-3.5 py-2.5 text-left text-xs font-medium transition ${
                  mode === m
                    ? 'border-brand-500/60 bg-brand-600/15 text-brand-300'
                    : 'border-slate-800 bg-surface-950 text-slate-300 hover:border-slate-700'
                }`}
              >
                {MODE_LABELS[m]}
              </button>
            ))}
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-300">Target Role</label>
            <select
              value={targetRole}
              onChange={(e) => {
                setTargetRole(e.target.value);
                setTitle(`${e.target.value} Mock`);
              }}
              className="input-dark py-2 text-xs"
            >
              {TARGET_ROLES.map((role) => (
                <option key={role} value={role}>
                  {role}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-300">Difficulty</label>
            <select
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value as Difficulty)}
              className="input-dark py-2 text-xs"
            >
              <option value="beginner">Beginner</option>
              <option value="intermediate">Intermediate</option>
              <option value="advanced">Advanced</option>
            </select>
          </div>
        </div>

        {mode === 'resume_jd' && (
          <div className="space-y-3 rounded-xl border border-slate-800 bg-surface-950/60 p-3.5">
            <div>
              <label className="mb-1 block text-xs text-slate-400">Resume / CV</label>
              <select
                value={resumeDocId}
                onChange={(e) => setResumeDocId(e.target.value)}
                className="input-dark py-2 text-xs"
              >
                <option value="">Select uploaded resume…</option>
                {resumes.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.file_name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Job Description</label>
              <select
                value={jdDocId}
                onChange={(e) => setJdDocId(e.target.value)}
                className="input-dark py-2 text-xs"
              >
                <option value="">Select uploaded JD…</option>
                {jds.map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.file_name}
                  </option>
                ))}
              </select>
            </div>
            {(resumes.length === 0 || jds.length === 0) && (
              <button
                type="button"
                onClick={() => setActiveTab('documents')}
                className="text-xs font-medium text-brand-400 hover:underline"
              >
                + Upload missing documents in Knowledge Base
              </button>
            )}
          </div>
        )}

        {mode === 'notes_drill' && (
          <div className="rounded-xl border border-slate-800 bg-surface-950/60 p-3.5">
            <div className="mb-2 text-xs text-slate-400">Select Project Reports / Study Notes</div>
            {notes.length === 0 ? (
              <button
                type="button"
                onClick={() => setActiveTab('documents')}
                className="text-xs font-medium text-brand-400 hover:underline"
              >
                + Upload study notes first
              </button>
            ) : (
              <div className="space-y-1.5 max-h-32 overflow-y-auto">
                {notes.map((n) => (
                  <label
                    key={n.id}
                    className="flex cursor-pointer items-center gap-2 text-xs text-slate-200"
                  >
                    <input
                      type="checkbox"
                      checked={selectedNoteIds.includes(n.id)}
                      onChange={() => toggleNoteSelection(n.id)}
                      className="accent-brand-500"
                    />
                    <span className="truncate">{n.file_name}</span>
                  </label>
                ))}
              </div>
            )}
          </div>
        )}

        <div className="mt-auto pt-2">
          <button
            type="submit"
            disabled={creating || sidecar.state !== 'ready'}
            className="btn-primary w-full py-3"
          >
            {creating ? 'Creating Session…' : 'Create Session & Open Studio'}
            <ArrowRight className="h-4 w-4" />
          </button>
          <p className="mt-2 text-center text-[11px] text-slate-500">
            Session settings are saved locally in SQLite.
          </p>
        </div>
      </form>
    </div>
  );
};
