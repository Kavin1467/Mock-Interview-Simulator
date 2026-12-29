"""Live coding challenge catalog and sandboxed local code execution API."""

from __future__ import annotations

import shutil
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.db.repositories.coding_repo import CodingRepository
from app.db.repositories.sessions_repo import SessionsRepository
from app.services.sandbox.challenges import CHALLENGES, list_public_challenges
from app.services.sandbox.runner import execute_against_tests

router = APIRouter(prefix="/api/coding", tags=["coding"])


class CodeSubmitRequest(BaseModel):
    challenge_id: str
    language: Literal["python", "java", "cpp", "javascript"]
    source_code: str = Field(..., min_length=1, max_length=50000)


@router.get("/challenges")
def get_challenges() -> dict[str, Any]:
    availability = {
        "python": True,
        "java": bool(shutil.which("javac") and shutil.which("java")),
        "cpp": bool(shutil.which("g++")),
        "javascript": bool(shutil.which("node")),
    }
    return {
        "challenges": list_public_challenges(),
        "language_availability": availability,
    }


@router.post("/sessions/{session_id}/submit")
def submit_code(
    session_id: str,
    payload: CodeSubmitRequest,
    request: Request,
) -> dict[str, Any]:
    settings = request.app.state.settings
    if not SessionsRepository(settings.db_path).get_by_id(session_id):
        raise HTTPException(status_code=404, detail="Session not found.")

    challenge = CHALLENGES.get(payload.challenge_id)
    if not challenge:
        raise HTTPException(status_code=404, detail="Challenge not found.")

    exec_res = execute_against_tests(
        language=payload.language,
        source_code=payload.source_code,
        test_cases=challenge["test_cases"],
        sandbox_root=settings.temp_sandbox_dir,
        timeout_sec=3.0,
    )

    saved = CodingRepository(settings.db_path).save_submission(
        session_id=session_id,
        challenge_id=challenge["id"],
        challenge_title=challenge["title"],
        language=payload.language,
        source_code=payload.source_code,
        exec_result=exec_res,
    )
    return {"submission": saved}


@router.get("/sessions/{session_id}/submissions")
def list_submissions(session_id: str, request: Request) -> dict[str, Any]:
    repo = CodingRepository(request.app.state.settings.db_path)
    return {
        "session_id": session_id,
        "submissions": repo.list_by_session(session_id),
        "best_score": repo.best_score_for_session(session_id),
    }
