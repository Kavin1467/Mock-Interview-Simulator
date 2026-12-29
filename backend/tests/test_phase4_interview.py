"""Phase 4 tests: NLP speech metrics, STAR detector, AES scorer, adaptive follow-ups & voice API."""

from __future__ import annotations

import io
import wave
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.nlp.aes_scorer import compute_unified_readiness
from app.services.nlp.speech_metrics import analyze_speech_delivery
from app.services.nlp.star_detector import detect_star_structure
from app.services.voice.stt_service import estimate_wav_duration_and_pause

TOKEN = "phase4-test-token"


def _make_client(tmp_path: Path) -> TestClient:
    return TestClient(create_app(settings=Settings(data_dir=tmp_path, auth_token=TOKEN)))


def _make_silence_wav_bytes(duration_sec: float = 1.0, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * int(duration_sec * sample_rate))
    return buf.getvalue()


def test_speech_metrics_star_and_unified_rubric() -> None:
    transcript = (
        "Um when I was working on a project, my task was to reduce API latency. "
        "I implemented Redis caching and basically added a database index. "
        "As a result latency improved by 40% for all users."
    )
    m = analyze_speech_delivery(
        transcript,
        audio_duration_sec=16.0,
        pause_ratio=0.1,
        expected_keywords=["Redis", "index", "latency"],
    )
    assert m.filler_count >= 2
    assert "um" in m.filler_breakdown
    assert "basically" in m.filler_breakdown
    assert "Redis" in m.matched_keywords
    assert any(tok["kind"] == "filler" for tok in m.annotated_tokens)
    assert any(tok["kind"] == "keyword" for tok in m.annotated_tokens)
    assert 120 <= m.wpm <= 165

    star = detect_star_structure(transcript)
    assert star["S"] and star["T"] and star["A"] and star["R"]
    assert star["score"] == 100.0

    with_cam = compute_unified_readiness(technical_score=80, communication_score=70, behavior_score=90)
    assert with_cam["overall_readiness_score"] == 79.5
    assert with_cam["camera_off_adjusted"] is False

    no_cam = compute_unified_readiness(technical_score=80, communication_score=70, behavior_score=None)
    assert no_cam["overall_readiness_score"] == 76.0
    assert no_cam["camera_off_adjusted"] is True


def test_wav_pause_estimator() -> None:
    wav = _make_silence_wav_bytes(1.0)
    dur, pause = estimate_wav_duration_and_pause(wav)
    assert 0.95 <= dur <= 1.05
    assert pause >= 0.95


def test_interview_generate_evaluate_and_follow_up(tmp_path: Path) -> None:
    headers = {"X-Sidecar-Token": TOKEN}
    with _make_client(tmp_path) as client:
        # Upload a tiny resume so resume_jd mode grounds questions
        r_res = client.post(
            "/api/documents/upload",
            headers=headers,
            files={
                "file": (
                    "resume.txt",
                    b"Skills: Python, FastAPI, PostgreSQL, Docker.\nProjects\nMock Interviewer: REST API with FastAPI",
                    "text/plain",
                )
            },
            data={"doc_role": "resume"},
        )
        assert r_res.status_code == 201
        resume_id = r_res.json()["id"]

        s_res = client.post(
            "/api/sessions",
            headers=headers,
            json={
                "title": "Phase 4 Interview",
                "mode": "resume_jd",
                "target_role": "Backend Developer",
                "difficulty": "intermediate",
                "resume_doc_id": resume_id,
                "camera_enabled": False,
                "voice_enabled": True,
            },
        )
        assert s_res.status_code == 201
        session_id = s_res.json()["id"]

        gen = client.post(
            f"/api/interview/sessions/{session_id}/generate-questions",
            headers=headers,
            json={"count": 4},
        )
        assert gen.status_code == 200
        questions = gen.json()["questions"]
        assert len(questions) == 4
        assert questions[0]["question_type"] == "project_deep_dive"

        # Submit a brief answer to trigger adaptive follow-up generation
        ans = client.post(
            f"/api/interview/sessions/{session_id}/answer",
            headers=headers,
            json={
                "question_id": questions[0]["id"],
                "transcript_text": "I used it in my project to build endpoints.",
                "input_mode": "text",
            },
        )
        assert ans.status_code == 200
        body = ans.json()
        assert 0 <= body["response"]["technical_score"] <= 100
        assert 0 <= body["response"]["communication_score"] <= 100
        assert body["follow_up_question"] is not None
        assert body["follow_up_question"]["question_type"] == "follow_up"

        # Voice status endpoint works cleanly offline
        vs = client.get("/api/voice/status", headers=headers)
        assert vs.status_code == 200
        assert "stt" in vs.json()
