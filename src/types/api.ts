export type DocRole = 'resume' | 'job_description' | 'project_report' | 'study_notes';
export type InterviewMode = 'resume_jd' | 'notes_drill' | 'general_role';
export type Difficulty = 'beginner' | 'intermediate' | 'advanced';
export type LlmProvider = 'offline_rules' | 'ollama' | 'gemini';
export type NavTab = 'setup' | 'documents' | 'studio' | 'quiz' | 'coding' | 'analytics' | 'history' | 'settings';

export type SidecarState = 'idle' | 'starting' | 'ready' | 'error' | 'stopping' | 'stopped';

export interface SidecarInfo {
  state: SidecarState;
  baseUrl: string;
  wsBaseUrl: string;
  port: number;
  token: string;
  pid: number | null;
  error: string | null;
  isPackagedSidecar: boolean;
}

export interface DocumentItem {
  id: string;
  file_name: string;
  file_ext: string;
  file_size_bytes: number;
  sha256_hash: string;
  doc_role: DocRole;
  page_count: number | null;
  chunk_count: number;
  status: string;
  error_message: string | null;
  extracted_skills: string[];
  extracted_metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface SessionCreatePayload {
  title: string;
  mode: InterviewMode;
  target_role: string;
  difficulty: Difficulty;
  resume_doc_id?: string | null;
  jd_doc_id?: string | null;
  notes_doc_ids?: string[];
  camera_enabled: boolean;
  voice_enabled: boolean;
  llm_provider_used?: LlmProvider;
  consent_accepted_at?: string | null;
}

export interface SessionItem {
  id: string;
  title: string;
  mode: InterviewMode;
  target_role: string;
  difficulty: Difficulty;
  resume_doc_id: string | null;
  jd_doc_id: string | null;
  notes_doc_ids: string[];
  camera_enabled: boolean;
  voice_enabled: boolean;
  llm_provider_used: LlmProvider;
  status: string;
  consent_accepted_at: string | null;
  started_at: string | null;
  completed_at: string | null;
  duration_seconds: number;
  created_at: string;
}

export interface ToolchainInfo {
  available: boolean;
  path: string | null;
  version: string | null;
}

export interface Capabilities {
  toolchains: Record<string, ToolchainInfo>;
  features: Record<string, boolean>;
}

export interface DocumentChunk {
  id: string;
  document_id: string;
  chunk_index: number;
  page_or_section: string | null;
  content: string;
  token_estimate: number;
  faiss_vector_id: number | null;
}

export interface RagSearchHit {
  chunk_id: string;
  document_id: string;
  file_name: string;
  doc_role: DocRole;
  page_or_section: string | null;
  content: string;
  score: number;
}

export interface RagSearchResult {
  query: string;
  hits: RagSearchHit[];
  embedding_backend: string;
  vector_store_backend: string;
}

export interface SkillGapResult {
  resume_doc_id: string;
  resume_file_name: string;
  jd_doc_id: string;
  jd_file_name: string;
  match_pct: number;
  semantic_alignment_pct: number;
  matched_skills: string[];
  missing_skills: string[];
  bonus_skills: string[];
  priority_topics: string[];
  summary: string;
  embedding_backend: string;
}

export interface RagStatus {
  embedding_backend: string;
  minilm_cached: boolean;
  vector_store_backend: string;
  dimension: number;
  vector_count: number;
  index_size_bytes: number;
  chunk_count_db: number;
}

export type NudgeCode = 'good' | 'look_at_camera' | 'relax_posture' | 'steady_head' | 'face_missing';

export interface BehaviorSample {
  timestamp_ms: number;
  face_detected: boolean;
  eye_contact_score: number | null;
  gaze_pitch_deg: number | null;
  gaze_yaw_deg: number | null;
  gaze_roll_deg: number | null;
  dominant_emotion: 'neutral' | 'happy' | 'stressed' | 'surprised' | 'unknown';
  emotion_scores: Record<string, number>;
  composure_score: number | null;
  posture_score: number | null;
  shoulder_tilt_deg: number | null;
  head_movement_score: number | null;
  is_nodding: boolean;
  confidence_proxy: number | null;
  analyzer_backend: string;
  nudge: NudgeCode;
}

export interface BehaviorTelemetryPacket {
  type: string;
  running: boolean;
  analyzer_backend: string;
  error: string | null;
  sample: BehaviorSample | null;
}

export interface BehaviorSummary {
  sample_count: number;
  face_detected_ratio: number;
  eye_contact_avg: number | null;
  composure_avg: number | null;
  posture_avg: number | null;
  head_movement_avg: number | null;
  behavior_pillar_score: number | null;
  emotion_distribution: Record<string, number>;
}

export interface AnnotatedToken {
  text: string;
  kind: 'normal' | 'filler' | 'keyword';
}

export interface StarBreakdown {
  S: boolean;
  T: boolean;
  A: boolean;
  R: boolean;
  score: number;
  missing: string[];
}

export interface InterviewResponseItem {
  id: string;
  session_id: string;
  question_id: string;
  transcript_text: string;
  input_mode: 'voice' | 'text';
  audio_duration_sec: number;
  word_count: number;
  wpm: number;
  filler_count: number;
  filler_breakdown: Record<string, number>;
  pause_ratio: number;
  avg_sentence_length: number;
  vocab_ttr: number;
  star_breakdown: StarBreakdown;
  semantic_similarity: number;
  keyword_coverage: number;
  matched_keywords: string[];
  missing_keywords: string[];
  technical_score: number;
  communication_score: number;
  annotated_tokens: AnnotatedToken[];
  feedback_summary: string;
  created_at: string;
}

export interface InterviewQuestionItem {
  id: string;
  session_id: string;
  parent_question_id: string | null;
  order_index: number;
  question_type: 'technical' | 'behavioral' | 'project_deep_dive' | 'follow_up';
  prompt_text: string;
  ideal_answer_rubric: string;
  expected_keywords: string[];
  source_chunk_ids: string[];
  source_label: string | null;
  difficulty: Difficulty;
  created_at: string;
  response?: InterviewResponseItem | null;
}

export interface VoiceStatus {
  tts_available: boolean;
  tts_speaking: boolean;
  ollama_available: boolean;
  stt: {
    stt_installed: boolean;
    default_model: string;
    cached_models: string[];
    ready_offline: boolean;
    models_dir: string;
  };
}

export interface QuizQuestionItem {
  id: string;
  session_id: string;
  order_index: number;
  question_text: string;
  options: string[];
  selected_option_index: number | null;
  correct_option_index?: number;
  explanation?: string;
  is_correct: boolean;
  timed_out: boolean;
  time_limit_sec: number;
  time_taken_ms: number;
  topic_tag: string | null;
  answered: boolean;
}

export interface QuizSummary {
  total: number;
  answered: number;
  correct: number;
  accuracy_pct: number | null;
}

export type CodingLanguage = 'python' | 'java' | 'cpp' | 'javascript';

export interface CodingChallenge {
  id: string;
  title: string;
  difficulty: Difficulty;
  expected_complexity: string;
  description: string;
  starter_code: Record<CodingLanguage, string>;
  sample_tests: { input: string; expected: string; hidden: boolean }[];
  total_tests: number;
}

export interface CodeTestResult {
  case_index: number;
  hidden: boolean;
  passed: boolean;
  timed_out: boolean;
  exec_time_ms: number;
  expected: string;
  actual: string;
}

export interface CodeSubmissionItem {
  id: string;
  challenge_id: string;
  challenge_title: string;
  language: CodingLanguage;
  passed_tests: number;
  total_tests: number;
  exec_time_ms: number;
  timed_out: boolean;
  compile_or_runtime_err: string | null;
  test_results: CodeTestResult[];
  estimated_complexity: string | null;
  correctness_score: number;
  created_at: string;
}

export interface SessionAnalyticsPayload {
  session: SessionItem;
  report: {
    id: string;
    session_id: string;
    overall_readiness_score: number;
    technical_pillar_score: number;
    quiz_accuracy_score: number | null;
    coding_score: number | null;
    communication_pillar_score: number;
    behavior_pillar_score: number | null;
    eye_contact_avg: number | null;
    composure_avg: number | null;
    posture_avg: number | null;
    avg_wpm: number | null;
    total_fillers: number;
    resume_jd_gap: Partial<SkillGapResult>;
    radar_breakdown: Record<string, number>;
    recommendations: string[];
    pdf_path: string | null;
    generated_at: string;
  };
  weights_applied: { technical: number; communication: number; behavior: number };
  camera_off_adjusted: boolean;
  radar_data: { metric: string; score: number }[];
  behavior_timeline: { sec: number; confidence: number; eye_contact: number; posture: number }[];
  behavior_summary: BehaviorSummary;
  quiz_summary: QuizSummary;
  coding_submissions: CodeSubmissionItem[];
  annotated_qa: InterviewQuestionItem[];
}

export interface HistoryTrendItem {
  session_id: string;
  title: string;
  target_role: string;
  created_at: string;
  overall_readiness_score: number;
  technical_pillar_score: number;
  communication_pillar_score: number;
  behavior_pillar_score: number | null;
}

export const DOC_ROLE_LABELS: Record<DocRole, string> = {
  resume: 'Resume / CV',
  job_description: 'Job Description',
  project_report: 'Project Report',
  study_notes: 'Study Notes',
};

export const TARGET_ROLES = [
  'Software Developer',
  'AI / ML Engineer',
  'Data Analyst',
  'Frontend Developer',
  'Backend Developer',
  'HR / Behavioral',
] as const;

export const MODE_LABELS: Record<InterviewMode, string> = {
  resume_jd: 'Resume + JD Targeted',
  notes_drill: 'Document / Notes Study Drill',
  general_role: 'General Role-Based',
};
