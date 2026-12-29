"""Phase 6 tests: unified analytics aggregation, history trends & ReportLab PDF export."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

TOKEN = "phase6-test-token"


def _make_client(tmp_path: Path) -> TestClient:
    return TestClient(create_app(settings=Settings(data_dir=tmp_path, auth_token=TOKEN)))


def test_full_end_to_end_analytics_and_pdf_export(tmp_path: Path) -> None:
    headers = {"X-Sidecar-Token": TOKEN}
    with _make_client(tmp_path) as client:
        # 1. Upload Resume & JD
        r_doc = client.post(
            "/api/documents/upload",
            headers=headers,
            files={"file": ("resume.txt", b"Python FastAPI React PostgreSQL Docker REST API", "text/plain")},
            data={"doc_role": "resume"},
        ).json()
        j_doc = client.post(
            "/api/documents/upload",
            headers=headers,
            files={"file": ("jd.txt", b"Required: Python FastAPI PostgreSQL Kubernetes AWS", "text/plain")},
            data={"doc_role": "job_description"},
        ).json()

        # 2. Create Session linked to Resume + JD
        session_id = client.post(
            "/api/sessions",
            headers=headers,
            json={
                "title": "Final Capstone Demo",
                "mode": "resume_jd",
                "target_role": "Backend Developer",
                "difficulty": "intermediate",
                "resume_doc_id": r_doc["id"],
                "jd_doc_id": j_doc["id"],
                "camera_enabled": True,
                "voice_enabled": True,
            },
        ).json()["id"]

        # 3. Generate & answer 1 interview question
        qs = client.post(
            f"/api/interview/sessions/{session_id}/generate-questions",
            headers=headers,
            json={"count": 3},
        ).json()["questions"]
        client.post(
            f"/api/interview/sessions/{session_id}/answer",
            headers=headers,
            json={
                "question_id": qs[0]["id"],
                "transcript_text": (
                    "Um I implemented FastAPI endpoints with PostgreSQL migrations and basically "
                    "tested all edge cases with pytest, resulting in reliable deployments."
                ),
                "input_mode": "voice",
                "audio_duration_sec": 10.0,
                "pause_ratio": 0.12,
                "allow_follow_up": False,
            },
        )

        # 4. Generate & answer 1 quiz MCQ
        quiz_qs = client.post(
            f"/api/quiz/sessions/{session_id}/generate",
            headers=headers,
            json={"count": 2},
        ).json()["questions"]
        client.post(
            f"/api/quiz/sessions/{session_id}/answer",
            headers=headers,
            json={
                "attempt_id": quiz_qs[0]["id"],
                "selected_option_index": 0,
                "timed_out": False,
                "time_taken_ms": 3500,
            },
        )

        # 5. Add synthetic behavior sample
        client.app.state.behavior_worker.ingest_external_sample(
            session_id=session_id,
            question_id=qs[0]["id"],
            sample={
                "timestamp_ms": 1000,
                "face_detected": True,
                "eye_contact_score": 85.0,
                "gaze_pitch_deg": 2.0,
                "gaze_yaw_deg": 3.0,
                "gaze_roll_deg": 1.0,
                "dominant_emotion": "happy",
                "emotion_scores": {"neutral": 0.4, "happy": 0.6, "stressed": 0.0, "surprised": 0.0},
                "posture_score": 90.0,
                "shoulder_tilt_deg": 1.0,
                "head_movement_score": 88.0,
                "confidence_proxy": 88.0,
            },
        )

        # 6. Fetch unified analytics payload
        a_res = client.get(f"/api/analytics/sessions/{session_id}", headers=headers)
        assert a_res.status_code == 200
        payload = a_res.json()
        report = payload["report"]
        assert 0 < report["overall_readiness_score"] <= 100
        assert report["behavior_pillar_score"] == 88.0
        assert report["total_fillers"] >= 2
        assert len(report["recommendations"]) >= 3
        assert report["resume_jd_gap"]["match_pct"] > 0
        assert len(payload["radar_data"]) == 6
        assert len(payload["behavior_timeline"]) == 1

        # 7. Check history trends
        trends = client.get("/api/analytics/history-trends", headers=headers).json()["trends"]
        assert len(trends) == 1
        assert trends[0]["session_id"] == session_id

        # 8. Export & download real PDF via ReportLab
        exp = client.post(f"/api/analytics/sessions/{session_id}/export-pdf", headers=headers)
        assert exp.status_code == 200
        pdf_path = Path(exp.json()["pdf_path"])
        assert pdf_path.exists()
        assert pdf_path.read_bytes().startswith(b"%PDF")

        dl = client.get(f"/api/analytics/sessions/{session_id}/download-pdf", headers=headers)
        assert dl.status_code == 200
        assert dl.headers["content-type"] == "application/pdf"

        # Clean up exported file in user's Downloads/Documents after test
        pdf_path.unlink(missing_ok=True)
