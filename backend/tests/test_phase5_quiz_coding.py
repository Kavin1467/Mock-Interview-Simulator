"""Phase 5 tests: timed MCQ quiz API, sandboxed Python/Java execution, safety guards & timeouts."""

from __future__ import annotations

import shutil
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.sandbox.challenges import CHALLENGES

TOKEN = "phase5-test-token"


def _make_client(tmp_path: Path) -> TestClient:
    return TestClient(create_app(settings=Settings(data_dir=tmp_path, auth_token=TOKEN)))


def test_quiz_generate_answer_and_accuracy(tmp_path: Path) -> None:
    headers = {"X-Sidecar-Token": TOKEN}
    with _make_client(tmp_path) as client:
        session_id = client.post(
            "/api/sessions",
            headers=headers,
            json={
                "title": "Quiz Test Session",
                "mode": "general_role",
                "target_role": "Software Developer",
                "difficulty": "intermediate",
            },
        ).json()["id"]

        gen = client.post(
            f"/api/quiz/sessions/{session_id}/generate",
            headers=headers,
            json={"count": 4, "time_limit_sec": 30},
        )
        assert gen.status_code == 200
        questions = gen.json()["questions"]
        assert len(questions) == 4
        # Unanswered questions should not leak correct_option_index
        assert "correct_option_index" not in questions[0]

        ans = client.post(
            f"/api/quiz/sessions/{session_id}/answer",
            headers=headers,
            json={
                "attempt_id": questions[0]["id"],
                "selected_option_index": 0,
                "timed_out": False,
                "time_taken_ms": 4200,
            },
        )
        assert ans.status_code == 200
        assert ans.json()["attempt"]["answered"] is True
        assert "explanation" in ans.json()["attempt"]
        assert ans.json()["summary"]["answered"] == 1


def test_coding_sandbox_python_safety_and_timeout(tmp_path: Path) -> None:
    headers = {"X-Sidecar-Token": TOKEN}
    with _make_client(tmp_path) as client:
        session_id = client.post(
            "/api/sessions",
            headers=headers,
            json={
                "title": "Coding Test Session",
                "mode": "general_role",
                "target_role": "Software Developer",
                "difficulty": "intermediate",
            },
        ).json()["id"]

        catalog = client.get("/api/coding/challenges", headers=headers)
        assert catalog.status_code == 200
        assert catalog.json()["language_availability"]["python"] is True

        # 1. Valid Python solution passes all 4 hidden+public tests
        ok_sub = client.post(
            f"/api/coding/sessions/{session_id}/submit",
            headers=headers,
            json={
                "challenge_id": "two-sum",
                "language": "python",
                "source_code": CHALLENGES["two-sum"]["starter_code"]["python"],
            },
        )
        assert ok_sub.status_code == 200
        sub = ok_sub.json()["submission"]
        assert sub["passed_tests"] == 4
        assert sub["total_tests"] == 4
        assert sub["correctness_score"] == 100.0
        assert sub["estimated_complexity"] == "O(n)"

        # 2. Dangerous import blocked by static AST guard
        bad_sub = client.post(
            f"/api/coding/sessions/{session_id}/submit",
            headers=headers,
            json={
                "challenge_id": "two-sum",
                "language": "python",
                "source_code": "import subprocess\nsubprocess.run(['echo', 'hi'])\n",
            },
        )
        assert bad_sub.status_code == 200
        assert "Blocked import" in (bad_sub.json()["submission"]["compile_or_runtime_err"] or "")
        assert bad_sub.json()["submission"]["correctness_score"] == 0.0

        # 3. Infinite loop killed cleanly by timeout watchdog
        loop_sub = client.post(
            f"/api/coding/sessions/{session_id}/submit",
            headers=headers,
            json={
                "challenge_id": "two-sum",
                "language": "python",
                "source_code": "while True:\n    pass\n",
            },
        )
        assert loop_sub.status_code == 200
        assert loop_sub.json()["submission"]["timed_out"] is True

        # 4. Also test Java if JDK is installed on this PC
        if shutil.which("javac") and shutil.which("java"):
            java_sub = client.post(
                f"/api/coding/sessions/{session_id}/submit",
                headers=headers,
                json={
                    "challenge_id": "valid-parentheses",
                    "language": "java",
                    "source_code": CHALLENGES["valid-parentheses"]["starter_code"]["java"],
                },
            )
            assert java_sub.status_code == 200
            assert java_sub.json()["submission"]["passed_tests"] == 4
