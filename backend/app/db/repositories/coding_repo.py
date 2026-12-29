"""SQLite repository for sandboxed live code_submissions."""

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
        "session_id": row["session_id"],
        "challenge_id": row["challenge_id"],
        "challenge_title": row["challenge_title"],
        "language": row["language"],
        "source_code": row["source_code"],
        "passed_tests": row["passed_tests"],
        "total_tests": row["total_tests"],
        "exec_time_ms": row["exec_time_ms"],
        "memory_kb": row["memory_kb"],
        "timed_out": bool(row["timed_out"]),
        "compile_or_runtime_err": row["compile_or_runtime_err"],
        "test_results": json.loads(row["test_results_json"] or "[]"),
        "estimated_complexity": row["estimated_complexity"],
        "correctness_score": row["correctness_score"],
        "created_at": row["created_at"],
    }


class CodingRepository:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def save_submission(
        self,
        *,
        session_id: str,
        challenge_id: str,
        challenge_title: str,
        language: str,
        source_code: str,
        exec_result: dict[str, Any],
    ) -> dict[str, Any]:
        sid = str(uuid.uuid4())
        with db_session(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO code_submissions (
                    id, session_id, challenge_id, challenge_title, language, source_code,
                    passed_tests, total_tests, exec_time_ms, timed_out,
                    compile_or_runtime_err, test_results_json, estimated_complexity,
                    correctness_score
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sid,
                    session_id,
                    challenge_id,
                    challenge_title,
                    language,
                    source_code,
                    int(exec_result["passed_tests"]),
                    int(exec_result["total_tests"]),
                    int(exec_result.get("exec_time_ms") or 0),
                    1 if exec_result.get("timed_out") else 0,
                    exec_result.get("compile_or_runtime_err"),
                    json.dumps(exec_result.get("test_results", [])),
                    exec_result.get("estimated_complexity"),
                    float(exec_result["correctness_score"]),
                ),
            )
            row = conn.execute("SELECT * FROM code_submissions WHERE id = ?", (sid,)).fetchone()
        return _row_to_dict(row)

    def list_by_session(self, session_id: str) -> list[dict[str, Any]]:
        with db_session(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM code_submissions WHERE session_id = ? ORDER BY created_at DESC",
                (session_id,),
            ).fetchall()
        return [_row_to_dict(r) for r in rows]

    def best_score_for_session(self, session_id: str) -> float | None:
        subs = self.list_by_session(session_id)
        if not subs:
            return None
        best_by_challenge: dict[str, float] = {}
        for s in subs:
            cid = s["challenge_id"]
            best_by_challenge[cid] = max(best_by_challenge.get(cid, 0.0), float(s["correctness_score"]))
        return round(sum(best_by_challenge.values()) / len(best_by_challenge), 1)
