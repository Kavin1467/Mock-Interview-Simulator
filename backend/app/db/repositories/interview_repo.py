"""SQLite repository for interview questions and candidate responses."""

from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any

from app.db.connection import db_session


def _q_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "session_id": row["session_id"],
        "parent_question_id": row["parent_question_id"],
        "order_index": row["order_index"],
        "question_type": row["question_type"],
        "prompt_text": row["prompt_text"],
        "ideal_answer_rubric": row["ideal_answer_rubric"],
        "expected_keywords": json.loads(row["expected_keywords_json"] or "[]"),
        "source_chunk_ids": json.loads(row["source_chunk_ids_json"] or "[]"),
        "source_label": row["source_label"],
        "difficulty": row["difficulty"],
        "created_at": row["created_at"],
    }


def _r_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "session_id": row["session_id"],
        "question_id": row["question_id"],
        "transcript_text": row["transcript_text"],
        "input_mode": row["input_mode"],
        "audio_duration_sec": row["audio_duration_sec"],
        "word_count": row["word_count"],
        "wpm": row["wpm"],
        "filler_count": row["filler_count"],
        "filler_breakdown": json.loads(row["filler_breakdown_json"] or "{}"),
        "pause_ratio": row["pause_ratio"],
        "avg_sentence_length": row["avg_sentence_length"],
        "vocab_ttr": row["vocab_ttr"],
        "star_breakdown": json.loads(row["star_breakdown_json"] or "{}"),
        "semantic_similarity": row["semantic_similarity"],
        "keyword_coverage": row["keyword_coverage"],
        "matched_keywords": json.loads(row["matched_keywords_json"] or "[]"),
        "missing_keywords": json.loads(row["missing_keywords_json"] or "[]"),
        "technical_score": row["technical_score"],
        "communication_score": row["communication_score"],
        "annotated_tokens": json.loads(row["annotated_tokens_json"] or "[]"),
        "feedback_summary": row["feedback_summary"],
        "created_at": row["created_at"],
    }


class InterviewRepository:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def next_order_index(self, session_id: str) -> int:
        with db_session(self.db_path) as conn:
            row = conn.execute(
                "SELECT COALESCE(MAX(order_index), -1) + 1 AS nxt FROM questions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        return int(row["nxt"]) if row else 0

    def add_question(
        self,
        *,
        session_id: str,
        prompt_text: str,
        question_type: str,
        difficulty: str,
        ideal_answer_rubric: str = "",
        expected_keywords: list[str] | None = None,
        source_chunk_ids: list[str] | None = None,
        source_label: str | None = None,
        parent_question_id: str | None = None,
        order_index: int | None = None,
    ) -> dict[str, Any]:
        qid = str(uuid.uuid4())
        idx = self.next_order_index(session_id) if order_index is None else order_index
        with db_session(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO questions (
                    id, session_id, parent_question_id, order_index, question_type,
                    prompt_text, ideal_answer_rubric, expected_keywords_json,
                    source_chunk_ids_json, source_label, difficulty
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    qid,
                    session_id,
                    parent_question_id,
                    idx,
                    question_type,
                    prompt_text,
                    ideal_answer_rubric,
                    json.dumps(expected_keywords or []),
                    json.dumps(source_chunk_ids or []),
                    source_label,
                    difficulty,
                ),
            )
            row = conn.execute("SELECT * FROM questions WHERE id = ?", (qid,)).fetchone()
        return _q_to_dict(row)

    def get_question(self, question_id: str) -> dict[str, Any] | None:
        with db_session(self.db_path) as conn:
            row = conn.execute("SELECT * FROM questions WHERE id = ?", (question_id,)).fetchone()
        return _q_to_dict(row) if row else None

    def list_questions(self, session_id: str) -> list[dict[str, Any]]:
        with db_session(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM questions WHERE session_id = ? ORDER BY order_index ASC",
                (session_id,),
            ).fetchall()
        return [_q_to_dict(r) for r in rows]

    def list_questions_with_responses(self, session_id: str) -> list[dict[str, Any]]:
        qs = self.list_questions(session_id)
        rs = self.list_responses(session_id)
        by_q: dict[str, dict[str, Any]] = {r["question_id"]: r for r in rs}
        for q in qs:
            q["response"] = by_q.get(q["id"])
        return qs

    def has_follow_up(self, parent_question_id: str) -> bool:
        with db_session(self.db_path) as conn:
            row = conn.execute(
                "SELECT 1 FROM questions WHERE parent_question_id = ? LIMIT 1",
                (parent_question_id,),
            ).fetchone()
        return row is not None

    def save_response(
        self,
        *,
        session_id: str,
        question_id: str,
        transcript_text: str,
        input_mode: str,
        audio_duration_sec: float,
        word_count: int,
        wpm: float,
        filler_count: int,
        filler_breakdown: dict[str, int],
        pause_ratio: float,
        avg_sentence_length: float,
        vocab_ttr: float,
        star_breakdown: dict[str, Any],
        semantic_similarity: float,
        keyword_coverage: float,
        matched_keywords: list[str],
        missing_keywords: list[str],
        technical_score: float,
        communication_score: float,
        annotated_tokens: list[dict[str, str]],
        feedback_summary: str,
    ) -> dict[str, Any]:
        rid = str(uuid.uuid4())
        with db_session(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO responses (
                    id, session_id, question_id, transcript_text, input_mode,
                    audio_duration_sec, word_count, wpm, filler_count, filler_breakdown_json,
                    pause_ratio, avg_sentence_length, vocab_ttr, star_breakdown_json,
                    semantic_similarity, keyword_coverage, matched_keywords_json,
                    missing_keywords_json, technical_score, communication_score,
                    annotated_tokens_json, feedback_summary
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rid, session_id, question_id, transcript_text, input_mode,
                    audio_duration_sec, word_count, wpm, filler_count, json.dumps(filler_breakdown),
                    pause_ratio, avg_sentence_length, vocab_ttr, json.dumps(star_breakdown),
                    semantic_similarity, keyword_coverage, json.dumps(matched_keywords),
                    json.dumps(missing_keywords), technical_score, communication_score,
                    json.dumps(annotated_tokens), feedback_summary,
                ),
            )
            row = conn.execute("SELECT * FROM responses WHERE id = ?", (rid,)).fetchone()
        return _r_to_dict(row)

    def list_responses(self, session_id: str) -> list[dict[str, Any]]:
        with db_session(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM responses WHERE session_id = ? ORDER BY created_at ASC",
                (session_id,),
            ).fetchall()
        return [_r_to_dict(r) for r in rows]

    def mark_session_in_progress(self, session_id: str) -> None:
        with db_session(self.db_path) as conn:
            conn.execute(
                """
                UPDATE sessions
                SET status = 'in_progress',
                    started_at = COALESCE(started_at, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
                WHERE id = ?
                """,
                (session_id,),
            )
