"""CRUD repository for the sessions table."""

from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any

from app.db.connection import db_session


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "title": row["title"],
        "mode": row["mode"],
        "target_role": row["target_role"],
        "difficulty": row["difficulty"],
        "resume_doc_id": row["resume_doc_id"],
        "jd_doc_id": row["jd_doc_id"],
        "notes_doc_ids": json.loads(row["notes_doc_ids_json"] or "[]"),
        "camera_enabled": bool(row["camera_enabled"]),
        "voice_enabled": bool(row["voice_enabled"]),
        "llm_provider_used": row["llm_provider_used"],
        "status": row["status"],
        "consent_accepted_at": row["consent_accepted_at"],
        "started_at": row["started_at"],
        "completed_at": row["completed_at"],
        "duration_seconds": row["duration_seconds"],
        "created_at": row["created_at"],
    }


class SessionsRepository:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def list_all(self) -> list[dict[str, Any]]:
        with db_session(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM sessions ORDER BY created_at DESC"
            ).fetchall()
        return [_row_to_dict(r) for r in rows]

    def get_by_id(self, session_id: str) -> dict[str, Any] | None:
        with db_session(self.db_path) as conn:
            row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        return _row_to_dict(row) if row else None

    def create(
        self,
        *,
        title: str,
        mode: str,
        target_role: str,
        difficulty: str,
        resume_doc_id: str | None = None,
        jd_doc_id: str | None = None,
        notes_doc_ids: list[str] | None = None,
        camera_enabled: bool = True,
        voice_enabled: bool = True,
        llm_provider_used: str = "offline_rules",
        consent_accepted_at: str | None = None,
    ) -> dict[str, Any]:
        session_id = str(uuid.uuid4())
        with db_session(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO sessions (
                    id, title, mode, target_role, difficulty,
                    resume_doc_id, jd_doc_id, notes_doc_ids_json,
                    camera_enabled, voice_enabled, llm_provider_used,
                    status, consent_accepted_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'created', ?)
                """,
                (
                    session_id,
                    title,
                    mode,
                    target_role,
                    difficulty,
                    resume_doc_id,
                    jd_doc_id,
                    json.dumps(notes_doc_ids or []),
                    1 if camera_enabled else 0,
                    1 if voice_enabled else 0,
                    llm_provider_used,
                    consent_accepted_at,
                ),
            )
            row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        return _row_to_dict(row)

    def delete(self, session_id: str) -> bool:
        with db_session(self.db_path) as conn:
            cur = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        return cur.rowcount > 0
