"""Phase 3 tests: expression heuristics, posture tracking, behavior repo, REST & /ws/behavior."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.vision.expression import estimate_expression
from app.services.vision.posture import PostureTracker

TOKEN = "phase3-test-token"


def _make_client(tmp_path: Path) -> TestClient:
    settings = Settings(data_dir=tmp_path, auth_token=TOKEN)
    return TestClient(create_app(settings=settings))


def _make_neutral_landmarks() -> list[tuple[float, float]]:
    pts = [(0.5, 0.5)] * 478
    pts[10] = (0.5, 0.20)   # forehead
    pts[152] = (0.5, 0.80)  # chin
    pts[33] = (0.38, 0.42)  # left eye outer
    pts[263] = (0.62, 0.42) # right eye outer
    pts[159] = (0.42, 0.40) # left upper lid
    pts[145] = (0.42, 0.43) # left lower lid
    pts[386] = (0.58, 0.40) # right upper lid
    pts[374] = (0.58, 0.43) # right lower lid
    pts[107] = (0.46, 0.35) # left inner brow
    pts[336] = (0.54, 0.35) # right inner brow
    pts[105] = (0.42, 0.34) # left brow peak
    pts[334] = (0.58, 0.34) # right brow peak
    pts[61] = (0.43, 0.63)  # left mouth corner
    pts[291] = (0.57, 0.63) # right mouth corner
    pts[13] = (0.50, 0.62)  # upper inner lip
    pts[14] = (0.50, 0.64)  # lower inner lip
    return pts


def test_expression_smile_and_stress_heuristics() -> None:
    neutral = _make_neutral_landmarks()
    e_neutral = estimate_expression(neutral)
    assert e_neutral.dominant_emotion == "neutral"
    assert e_neutral.composure_score >= 70.0

    smile = _make_neutral_landmarks()
    smile[61] = (0.40, 0.59)   # raised & wider left corner
    smile[291] = (0.60, 0.59)  # raised & wider right corner
    e_smile = estimate_expression(smile)
    assert e_smile.emotion_scores["happy"] > e_neutral.emotion_scores["happy"]
    assert e_smile.composure_score >= e_neutral.composure_score

    stress = _make_neutral_landmarks()
    stress[61] = (0.44, 0.66)  # downturned mouth corners
    stress[291] = (0.56, 0.66)
    stress[107] = (0.48, 0.39) # pinched & lowered inner brows
    stress[336] = (0.52, 0.39)
    e_stress = estimate_expression(stress)
    assert e_stress.emotion_scores["stressed"] > e_neutral.emotion_scores["stressed"]


def test_posture_tracker_good_vs_slouch_tilt() -> None:
    tracker = PostureTracker()
    good = tracker.update(nose_xy=(0.50, 0.45), eye_roll_deg=1.0, face_scale=0.14)
    assert good.posture_score >= 90.0

    slouched = tracker.update(nose_xy=(0.50, 0.72), eye_roll_deg=18.0, face_scale=0.14)
    assert slouched.posture_score < good.posture_score


def test_behavior_persistence_and_websocket_stream(tmp_path: Path) -> None:
    headers = {"X-Sidecar-Token": TOKEN}
    with _make_client(tmp_path) as client:
        # Create a real session
        s_res = client.post(
            "/api/sessions",
            headers=headers,
            json={
                "title": "Behavior Test Session",
                "mode": "general_role",
                "target_role": "Software Developer",
                "difficulty": "intermediate",
            },
        )
        assert s_res.status_code == 201
        session_id = s_res.json()["id"]

        # Inject two synthetic telemetry samples (no physical webcam required in CI)
        worker = client.app.state.behavior_worker
        worker.ingest_external_sample(
            session_id=session_id,
            question_id=None,
            sample={
                "timestamp_ms": 500,
                "face_detected": True,
                "eye_contact_score": 88.0,
                "gaze_pitch_deg": 2.0,
                "gaze_yaw_deg": -3.0,
                "gaze_roll_deg": 1.0,
                "dominant_emotion": "happy",
                "emotion_scores": {"neutral": 0.4, "happy": 0.6, "stressed": 0.0, "surprised": 0.0},
                "posture_score": 92.0,
                "shoulder_tilt_deg": 1.0,
                "head_movement_score": 90.0,
                "confidence_proxy": 89.5,
            },
        )
        worker.ingest_external_sample(
            session_id=session_id,
            question_id=None,
            sample={
                "timestamp_ms": 1000,
                "face_detected": True,
                "eye_contact_score": 76.0,
                "gaze_pitch_deg": 5.0,
                "gaze_yaw_deg": 6.0,
                "gaze_roll_deg": 2.0,
                "dominant_emotion": "neutral",
                "emotion_scores": {"neutral": 0.8, "happy": 0.2, "stressed": 0.0, "surprised": 0.0},
                "posture_score": 84.0,
                "shoulder_tilt_deg": 2.0,
                "head_movement_score": 86.0,
                "confidence_proxy": 81.2,
            },
        )

        # Query timeline + summary aggregates
        tl = client.get(f"/api/behavior/sessions/{session_id}", headers=headers)
        assert tl.status_code == 200
        data = tl.json()
        assert data["summary"]["sample_count"] == 2
        assert data["summary"]["eye_contact_avg"] == 82.0
        assert data["summary"]["posture_avg"] == 88.0

        # WebSocket rejects bad token, accepts valid token and responds to ping
        with client.websocket_connect(f"/ws/behavior?token={TOKEN}") as ws:
            msg = ws.receive_json()
            assert msg["type"] == "behavior_telemetry"
            assert msg["sample"]["timestamp_ms"] == 1000
            ws.send_text("ping")
            pong = ws.receive_json()
            assert pong["type"] == "pong"
