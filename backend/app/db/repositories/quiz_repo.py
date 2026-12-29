"""SQLite repository for timed MCQ quiz_attempts."""

from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any

from app.db.connection import db_session


def _row_to_dict(row: sqlite3.Row, *, include_answer: bool = True) -> dict[str, Any]:
    answered = row["selected_option_index"] is not None or bool(row["timed_out"])
    data: dict[str, Any] = {
        "id": row["id"],
        "session_id": row["session_id"],
        "order_index": row["order_index"],
        "question_text": row["question_text"],
        "options": json.loads(row["options_json"] or "[]"),
        "selected_option_index": row["selected_option_index"],
        "is_correct": bool(row["is_correct"]),
        "timed_out": bool(row["timed_out"]),
        "time_limit_sec": row["time_limit_sec"],
        "time_taken_ms": row["time_taken_ms"],
        "topic_tag": row["topic_tag"],
        "answered": answered,
        "created_at": row["created_at"],
    }
    if include_answer or answered:
        data["correct_option_index"] = row["correct_option_index"]
        data["explanation"] = row["explanation"]
    return data


class QuizRepository:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def insert_batch(
        self,
        session_id: str,
        items: list[dict[str, Any]],
        *,
        time_limit_sec: int = 30,
    ) -> list[dict[str, Any]]:
        created_ids: list[str] = []
        with db_session(self.db_path) as conn:
            for idx, q in enumerate(items):
                qid = str(uuid.uuid4())
                conn.execute(
                    """
                    INSERT INTO quiz_attempts (
                        id, session_id, order_index, question_text, options_json,
                        correct_option_index, time_limit_sec, topic_tag, explanation
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        qid,
                        session_id,
                        idx,
                        q["question_text"],
                        json.dumps(q["options"]),
                        int(q["correct_option_index"]),
                        time_limit_sec,
                        q.get("topic_tag"),
                        q.get("explanation", ""),
                    ),
                )
                created_ids.append(qid)
            rows = conn.execute(
                "SELECT * FROM quiz_attempts WHERE session_id = ? ORDER BY order_index ASC",
                (session_id,),
            ).fetchall()
        return [_row_to_dict(r, include_answer=False) for r in rows]

    def list_by_session(self, session_id: str, *, include_answers: bool = False) -> list[dict[str, Any]]:
        with db_session(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM quiz_attempts WHERE session_id = ? ORDER BY order_index ASC",
                (session_id,),
            ).fetchall()
        return [_row_to_dict(r, include_answer=include_answers) for r in rows]

    def submit_answer(
        self,
        *,
        session_id: str,
        attempt_id: str,
        selected_option_index: int | None,
        timed_out: bool,
        time_taken_ms: int,
    ) -> dict[str, Any] | None:
        with db_session(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM quiz_attempts WHERE id = ? AND session_id = ?",
                (attempt_id, session_id),
            ).fetchone()
            if not row:
                return None
            is_correct = (
                1
                if (not timed_out and selected_option_index is not None and selected_option_index == row["correct_option_index"])
                else 0
            )
            conn.execute(
                """
                UPDATE quiz_attempts
                SET selected_option_index = ?,
                    timed_out = ?,
                    is_correct = ?,
                    time_taken_ms = ?
                WHERE id = ?
                """,
                (
                    selected_option_index,
                    1 if timed_out else 0,
                    is_correct,
                    max(0, time_taken_ms),
                    attempt_id,
                ),
            )
            updated = conn.execute("SELECT * FROM quiz_attempts WHERE id = ?", (attempt_id,)).fetchone()
        return _row_to_dict(updated, include_answer=True)

    def summarize_session(self, session_id: str) -> dict[str, Any]:
        items = self.list_by_session(session_id, include_answers=True)
        if not items:
            return {"total": 0, "answered": 0, "correct": 0, "accuracy_pct": None}
        answered = [q for q in items if q["answered"]]
        correct = sum(1 for q in answered if q["is_correct"])
        pct = round((correct / len(answered)) * 100.0, 1) if answered else None
        return {
            "total": len(items),
            "answered": len(answered),
            "correct": correct,
            "accuracy_pct": pct,
        }
