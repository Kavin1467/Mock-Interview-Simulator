"""SQLite repository for behavioral_metrics time-series telemetry (no raw frames)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from app.db.connection import db_session


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "session_id": row["session_id"],
        "question_id": row["question_id"],
        "timestamp_ms": row["timestamp_ms"],
        "face_detected": bool(row["face_detected"]),
        "eye_contact_score": row["eye_contact_score"],
        "gaze_pitch_deg": row["gaze_pitch_deg"],
        "gaze_yaw_deg": row["gaze_yaw_deg"],
        "gaze_roll_deg": row["gaze_roll_deg"],
        "dominant_emotion": row["dominant_emotion"],
        "emotion_scores": json.loads(row["emotion_scores_json"] or "{}"),
        "posture_score": row["posture_score"],
        "shoulder_tilt_deg": row["shoulder_tilt_deg"],
        "head_movement_score": row["head_movement_score"],
        "confidence_proxy": row["confidence_proxy"],
    }


class BehaviorRepository:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def insert_sample(
        self,
        *,
        session_id: str,
        question_id: str | None,
        sample: dict[str, Any],
    ) -> None:
        with db_session(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO behavioral_metrics (
                    session_id, question_id, timestamp_ms, face_detected,
                    eye_contact_score, gaze_pitch_deg, gaze_yaw_deg, gaze_roll_deg,
                    dominant_emotion, emotion_scores_json,
                    posture_score, shoulder_tilt_deg, head_movement_score, confidence_proxy
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    question_id,
                    int(sample["timestamp_ms"]),
                    1 if sample.get("face_detected") else 0,
                    sample.get("eye_contact_score"),
                    sample.get("gaze_pitch_deg"),
                    sample.get("gaze_yaw_deg"),
                    sample.get("gaze_roll_deg"),
                    sample.get("dominant_emotion", "unknown"),
                    json.dumps(sample.get("emotion_scores", {})),
                    sample.get("posture_score"),
                    sample.get("shoulder_tilt_deg"),
                    sample.get("head_movement_score"),
                    sample.get("confidence_proxy"),
                ),
            )

    def list_by_session(self, session_id: str, limit: int = 1000) -> list[dict[str, Any]]:
        with db_session(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT * FROM behavioral_metrics
                WHERE session_id = ?
                ORDER BY timestamp_ms ASC
                LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()
        return [_row_to_dict(r) for r in rows]

    def summarize_session(self, session_id: str) -> dict[str, Any]:
        samples = self.list_by_session(session_id, limit=10_000)
        if not samples:
            return {
                "sample_count": 0,
                "face_detected_ratio": 0.0,
                "eye_contact_avg": None,
                "composure_avg": None,
                "posture_avg": None,
                "head_movement_avg": None,
                "behavior_pillar_score": None,
                "emotion_distribution": {},
            }

        detected = [s for s in samples if s["face_detected"]]
        face_ratio = round(len(detected) / len(samples), 3)

        def _avg(key: str) -> float | None:
            vals = [s[key] for s in detected if s.get(key) is not None]
            return round(sum(vals) / len(vals), 1) if vals else None

        eye_avg = _avg("eye_contact_score")
        posture_avg = _avg("posture_score")
        head_avg = _avg("head_movement_score")
        conf_avg = _avg("confidence_proxy")

        # Estimate composure from emotion distribution
        emotion_counts: dict[str, int] = {}
        composure_vals: list[float] = []
        for s in detected:
            dom = s.get("dominant_emotion") or "unknown"
            emotion_counts[dom] = emotion_counts.get(dom, 0) + 1
            scores = s.get("emotion_scores") or {}
            if scores:
                composure_vals.append(
                    scores.get("neutral", 0.0) * 84.0
                    + scores.get("happy", 0.0) * 96.0
                    + scores.get("surprised", 0.0) * 52.0
                    + scores.get("stressed", 0.0) * 38.0
                )

        composure_avg = round(sum(composure_vals) / len(composure_vals), 1) if composure_vals else None
        dist = {
            k: round(v / len(detected), 3) for k, v in emotion_counts.items()
        } if detected else {}

        return {
            "sample_count": len(samples),
            "face_detected_ratio": face_ratio,
            "eye_contact_avg": eye_avg,
            "composure_avg": composure_avg,
            "posture_avg": posture_avg,
            "head_movement_avg": head_avg,
            "behavior_pillar_score": conf_avg,
            "emotion_distribution": dist,
        }
