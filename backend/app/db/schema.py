"""Idempotent SQLite schema initializer covering all 9 core tables."""

from __future__ import annotations

from pathlib import Path

from app.db.connection import db_session

SCHEMA_VERSION = 1

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version     INTEGER PRIMARY KEY,
    applied_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

-- 1. Uploaded Documents
CREATE TABLE IF NOT EXISTS documents (
    id                      TEXT PRIMARY KEY,
    file_name               TEXT NOT NULL,
    file_ext                TEXT NOT NULL CHECK (file_ext IN ('.pdf', '.docx', '.txt', '.md')),
    file_size_bytes         INTEGER NOT NULL CHECK (file_size_bytes >= 0),
    sha256_hash             TEXT NOT NULL UNIQUE,
    doc_role                TEXT NOT NULL CHECK (doc_role IN ('resume', 'job_description', 'project_report', 'study_notes')),
    stored_path             TEXT,
    page_count              INTEGER,
    chunk_count             INTEGER NOT NULL DEFAULT 0,
    status                  TEXT NOT NULL DEFAULT 'uploaded' CHECK (status IN ('uploaded', 'processing', 'ready', 'failed')),
    error_message           TEXT,
    extracted_skills_json   TEXT NOT NULL DEFAULT '[]',
    extracted_metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at              TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at              TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_documents_role ON documents(doc_role);
CREATE INDEX IF NOT EXISTS idx_documents_status ON documents(status);

-- 2. Indexed Text Chunks mapped to local FAISS index
CREATE TABLE IF NOT EXISTS document_chunks (
    id                      TEXT PRIMARY KEY,
    document_id             TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index             INTEGER NOT NULL,
    page_or_section         TEXT,
    content                 TEXT NOT NULL,
    token_estimate          INTEGER NOT NULL DEFAULT 0,
    faiss_vector_id         INTEGER UNIQUE,
    created_at              TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (document_id, chunk_index)
);

CREATE INDEX IF NOT EXISTS idx_chunks_document ON document_chunks(document_id);

-- 3. Interview Sessions
CREATE TABLE IF NOT EXISTS sessions (
    id                      TEXT PRIMARY KEY,
    title                   TEXT NOT NULL,
    mode                    TEXT NOT NULL CHECK (mode IN ('resume_jd', 'notes_drill', 'general_role')),
    target_role             TEXT NOT NULL,
    difficulty              TEXT NOT NULL CHECK (difficulty IN ('beginner', 'intermediate', 'advanced')),
    resume_doc_id           TEXT REFERENCES documents(id) ON DELETE SET NULL,
    jd_doc_id               TEXT REFERENCES documents(id) ON DELETE SET NULL,
    notes_doc_ids_json      TEXT NOT NULL DEFAULT '[]',
    camera_enabled          INTEGER NOT NULL DEFAULT 1 CHECK (camera_enabled IN (0, 1)),
    voice_enabled           INTEGER NOT NULL DEFAULT 1 CHECK (voice_enabled IN (0, 1)),
    llm_provider_used       TEXT NOT NULL DEFAULT 'offline_rules' CHECK (llm_provider_used IN ('offline_rules', 'ollama', 'gemini')),
    status                  TEXT NOT NULL DEFAULT 'created' CHECK (status IN ('created', 'in_progress', 'completed', 'aborted')),
    consent_accepted_at     TEXT,
    started_at              TEXT,
    completed_at            TEXT,
    duration_seconds        INTEGER NOT NULL DEFAULT 0,
    created_at              TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_sessions_created ON sessions(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_sessions_status ON sessions(status);

-- 4. Generated Interview Questions
CREATE TABLE IF NOT EXISTS questions (
    id                      TEXT PRIMARY KEY,
    session_id              TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    parent_question_id      TEXT REFERENCES questions(id) ON DELETE SET NULL,
    order_index             INTEGER NOT NULL,
    question_type           TEXT NOT NULL CHECK (question_type IN ('technical', 'behavioral', 'project_deep_dive', 'follow_up')),
    prompt_text             TEXT NOT NULL,
    ideal_answer_rubric     TEXT NOT NULL DEFAULT '',
    expected_keywords_json  TEXT NOT NULL DEFAULT '[]',
    source_chunk_ids_json   TEXT NOT NULL DEFAULT '[]',
    source_label            TEXT,
    difficulty              TEXT NOT NULL CHECK (difficulty IN ('beginner', 'intermediate', 'advanced')),
    created_at              TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (session_id, order_index)
);

CREATE INDEX IF NOT EXISTS idx_questions_session ON questions(session_id);

-- 5. Candidate Spoken / Text Responses + NLP & AES Scores
CREATE TABLE IF NOT EXISTS responses (
    id                      TEXT PRIMARY KEY,
    session_id              TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    question_id             TEXT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    transcript_text         TEXT NOT NULL,
    input_mode              TEXT NOT NULL CHECK (input_mode IN ('voice', 'text')),
    audio_duration_sec      REAL NOT NULL DEFAULT 0.0,
    word_count              INTEGER NOT NULL DEFAULT 0,
    wpm                     REAL NOT NULL DEFAULT 0.0,
    filler_count            INTEGER NOT NULL DEFAULT 0,
    filler_breakdown_json   TEXT NOT NULL DEFAULT '{}',
    pause_ratio             REAL NOT NULL DEFAULT 0.0,
    avg_sentence_length     REAL NOT NULL DEFAULT 0.0,
    vocab_ttr               REAL NOT NULL DEFAULT 0.0,
    star_breakdown_json     TEXT NOT NULL DEFAULT '{}',
    semantic_similarity     REAL NOT NULL DEFAULT 0.0,
    keyword_coverage        REAL NOT NULL DEFAULT 0.0,
    matched_keywords_json   TEXT NOT NULL DEFAULT '[]',
    missing_keywords_json   TEXT NOT NULL DEFAULT '[]',
    technical_score         REAL NOT NULL DEFAULT 0.0 CHECK (technical_score BETWEEN 0 AND 100),
    communication_score     REAL NOT NULL DEFAULT 0.0 CHECK (communication_score BETWEEN 0 AND 100),
    annotated_tokens_json   TEXT NOT NULL DEFAULT '[]',
    feedback_summary        TEXT NOT NULL DEFAULT '',
    created_at              TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_responses_session ON responses(session_id);
CREATE INDEX IF NOT EXISTS idx_responses_question ON responses(question_id);

-- 6. Timed Technical Quiz (MCQ) Attempts
CREATE TABLE IF NOT EXISTS quiz_attempts (
    id                      TEXT PRIMARY KEY,
    session_id              TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    order_index             INTEGER NOT NULL,
    question_text           TEXT NOT NULL,
    options_json            TEXT NOT NULL,
    correct_option_index    INTEGER NOT NULL CHECK (correct_option_index BETWEEN 0 AND 3),
    selected_option_index   INTEGER CHECK (selected_option_index IS NULL OR selected_option_index BETWEEN 0 AND 3),
    is_correct              INTEGER NOT NULL DEFAULT 0 CHECK (is_correct IN (0, 1)),
    timed_out               INTEGER NOT NULL DEFAULT 0 CHECK (timed_out IN (0, 1)),
    time_limit_sec          INTEGER NOT NULL DEFAULT 30,
    time_taken_ms           INTEGER NOT NULL DEFAULT 0,
    topic_tag               TEXT,
    explanation             TEXT NOT NULL DEFAULT '',
    source_doc_id           TEXT REFERENCES documents(id) ON DELETE SET NULL,
    created_at              TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_quiz_session ON quiz_attempts(session_id);

-- 7. Live Coding Challenge Submissions
CREATE TABLE IF NOT EXISTS code_submissions (
    id                      TEXT PRIMARY KEY,
    session_id              TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    challenge_id            TEXT NOT NULL,
    challenge_title         TEXT NOT NULL,
    language                TEXT NOT NULL CHECK (language IN ('python', 'java', 'cpp', 'javascript')),
    source_code             TEXT NOT NULL,
    passed_tests            INTEGER NOT NULL DEFAULT 0,
    total_tests             INTEGER NOT NULL DEFAULT 0,
    exec_time_ms            INTEGER,
    memory_kb               INTEGER,
    timed_out               INTEGER NOT NULL DEFAULT 0 CHECK (timed_out IN (0, 1)),
    compile_or_runtime_err  TEXT,
    test_results_json       TEXT NOT NULL DEFAULT '[]',
    estimated_complexity    TEXT,
    correctness_score       REAL NOT NULL DEFAULT 0.0 CHECK (correctness_score BETWEEN 0 AND 100),
    created_at              TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_coding_session ON code_submissions(session_id);

-- 8. Real-Time Non-Verbal Telemetry (~500ms samples; NO raw frames stored)
CREATE TABLE IF NOT EXISTS behavioral_metrics (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id              TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    question_id             TEXT REFERENCES questions(id) ON DELETE SET NULL,
    timestamp_ms            INTEGER NOT NULL,
    face_detected           INTEGER NOT NULL DEFAULT 1 CHECK (face_detected IN (0, 1)),
    eye_contact_score       REAL CHECK (eye_contact_score BETWEEN 0 AND 100),
    gaze_pitch_deg          REAL,
    gaze_yaw_deg            REAL,
    gaze_roll_deg           REAL,
    dominant_emotion        TEXT CHECK (dominant_emotion IN ('neutral', 'happy', 'stressed', 'surprised', 'unknown')),
    emotion_scores_json     TEXT NOT NULL DEFAULT '{}',
    posture_score           REAL CHECK (posture_score BETWEEN 0 AND 100),
    shoulder_tilt_deg       REAL,
    head_movement_score     REAL CHECK (head_movement_score BETWEEN 0 AND 100),
    confidence_proxy        REAL CHECK (confidence_proxy BETWEEN 0 AND 100)
);

CREATE INDEX IF NOT EXISTS idx_behavior_session_ts ON behavioral_metrics(session_id, timestamp_ms);

-- 9. Final Unified Session Reports
CREATE TABLE IF NOT EXISTS final_reports (
    id                          TEXT PRIMARY KEY,
    session_id                  TEXT NOT NULL UNIQUE REFERENCES sessions(id) ON DELETE CASCADE,
    overall_readiness_score     REAL NOT NULL CHECK (overall_readiness_score BETWEEN 0 AND 100),
    technical_pillar_score      REAL NOT NULL CHECK (technical_pillar_score BETWEEN 0 AND 100),
    quiz_accuracy_score         REAL,
    coding_score                REAL,
    communication_pillar_score  REAL NOT NULL CHECK (communication_pillar_score BETWEEN 0 AND 100),
    behavior_pillar_score       REAL CHECK (behavior_pillar_score BETWEEN 0 AND 100),
    eye_contact_avg             REAL,
    composure_avg               REAL,
    posture_avg                 REAL,
    avg_wpm                     REAL,
    total_fillers               INTEGER NOT NULL DEFAULT 0,
    resume_jd_gap_json          TEXT NOT NULL DEFAULT '{}',
    radar_breakdown_json        TEXT NOT NULL DEFAULT '{}',
    recommendations_json        TEXT NOT NULL DEFAULT '[]',
    pdf_path                    TEXT,
    generated_at                TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
"""


def init_database(db_path: Path) -> None:
    """Create all tables and indexes idempotently."""
    with db_session(db_path) as conn:
        conn.executescript(SCHEMA_SQL)
        conn.execute(
            "INSERT OR IGNORE INTO schema_migrations (version) VALUES (?)",
            (SCHEMA_VERSION,),
        )
