"""SQLite repository for final_reports and cross-session history trends."""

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
        "overall_readiness_score": row["overall_readiness_score"],
        "technical_pillar_score": row["technical_pillar_score"],
        "quiz_accuracy_score": row["quiz_accuracy_score"],
        "coding_score": row["coding_score"],
        "communication_pillar_score": row["communication_pillar_score"],
        "behavior_pillar_score": row["behavior_pillar_score"],
        "eye_contact_avg": row["eye_contact_avg"],
        "composure_avg": row["composure_avg"],
        "posture_avg": row["posture_avg"],
        "avg_wpm": row["avg_wpm"],
        "total_fillers": row["total_fillers"],
        "resume_jd_gap": json.loads(row["resume_jd_gap_json"] or "{}"),
        "radar_breakdown": json.loads(row["radar_breakdown_json"] or "{}"),
        "recommendations": json.loads(row["recommendations_json"] or "[]"),
        "pdf_path": row["pdf_path"],
        "generated_at": row["generated_at"],
    }


class ReportsRepository:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def upsert_report(self, *, session_id: str, data: dict[str, Any]) -> dict[str, Any]:
        with db_session(self.db_path) as conn:
            existing = conn.execute(
                "SELECT id, pdf_path FROM final_reports WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            pdf_path = data.get("pdf_path") or (existing["pdf_path"] if existing else None)
            if existing:
                conn.execute(
                    """
                    UPDATE final_reports
                    SET overall_readiness_score = ?,
                        technical_pillar_score = ?,
                        quiz_accuracy_score = ?,
                        coding_score = ?,
                        communication_pillar_score = ?,
                        behavior_pillar_score = ?,
                        eye_contact_avg = ?,
                        composure_avg = ?,
                        posture_avg = ?,
                        avg_wpm = ?,
                        total_fillers = ?,
                        resume_jd_gap_json = ?,
                        radar_breakdown_json = ?,
                        recommendations_json = ?,
                        pdf_path = ?,
                        generated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                    WHERE session_id = ?
                    """,
                    (
                        data["overall_readiness_score"],
                        data["technical_pillar_score"],
                        data["quiz_accuracy_score"],
                        data["coding_score"],
                        data["communication_pillar_score"],
                        data["behavior_pillar_score"],
                        data["eye_contact_avg"],
                        data["composure_avg"],
                        data["posture_avg"],
                        data["avg_wpm"],
                        data["total_fillers"],
                        json.dumps(data["resume_jd_gap"]),
                        json.dumps(data["radar_breakdown"]),
                        json.dumps(data["recommendations"]),
                        pdf_path,
                        session_id,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO final_reports (
                        id, session_id, overall_readiness_score, technical_pillar_score,
                        quiz_accuracy_score, coding_score, communication_pillar_score,
                        behavior_pillar_score, eye_contact_avg, composure_avg, posture_avg,
                        avg_wpm, total_fillers, resume_jd_gap_json, radar_breakdown_json,
                        recommendations_json, pdf_path
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        session_id,
                        data["overall_readiness_score"],
                        data["technical_pillar_score"],
                        data["quiz_accuracy_score"],
                        data["coding_score"],
                        data["communication_pillar_score"],
                        data["behavior_pillar_score"],
                        data["eye_contact_avg"],
                        data["composure_avg"],
                        data["posture_avg"],
                        data["avg_wpm"],
                        data["total_fillers"],
                        json.dumps(data["resume_jd_gap"]),
                        json.dumps(data["radar_breakdown"]),
                        json.dumps(data["recommendations"]),
                        pdf_path,
                    ),
                )
            row = conn.execute(
                "SELECT * FROM final_reports WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        return _row_to_dict(row)

    def get_by_session(self, session_id: str) -> dict[str, Any] | None:
        with db_session(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM final_reports WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        return _row_to_dict(row) if row else None

    def set_pdf_path(self, session_id: str, pdf_path: str) -> None:
        with db_session(self.db_path) as conn:
            conn.execute(
                "UPDATE final_reports SET pdf_path = ? WHERE session_id = ?",
                (pdf_path, session_id),
            )

    def list_history_trends(self, limit: int = 20) -> list[dict[str, Any]]:
        with db_session(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT s.id AS session_id, s.title, s.target_role, s.created_at,
                       r.overall_readiness_score, r.technical_pillar_score,
                       r.communication_pillar_score, r.behavior_pillar_score
                FROM final_reports r
                JOIN sessions s ON s.id = r.session_id
                ORDER BY s.created_at ASC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]
