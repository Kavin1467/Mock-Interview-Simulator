"""Timed technical MCQ quiz generation and grading endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.db.repositories.documents_repo import DocumentsRepository
from app.db.repositories.quiz_repo import QuizRepository
from app.db.repositories.sessions_repo import SessionsRepository
from app.services.quiz.generator import generate_mcqs

router = APIRouter(prefix="/api/quiz", tags=["quiz"])


class QuizGenerateRequest(BaseModel):
    count: int = Field(default=5, ge=1, le=10)
    time_limit_sec: int = Field(default=30, ge=10, le=120)


class QuizAnswerRequest(BaseModel):
    attempt_id: str
    selected_option_index: int | None = Field(default=None, ge=0, le=3)
    timed_out: bool = False
    time_taken_ms: int = Field(default=0, ge=0)


@router.post("/sessions/{session_id}/generate")
def generate_quiz(
    session_id: str,
    payload: QuizGenerateRequest,
    request: Request,
) -> dict[str, Any]:
    db_path = request.app.state.settings.db_path
    s_repo = SessionsRepository(db_path)
    q_repo = QuizRepository(db_path)
    d_repo = DocumentsRepository(db_path)

    session = s_repo.get_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")

    existing = q_repo.list_by_session(session_id)
    if existing:
        return {
            "session_id": session_id,
            "questions": existing,
            "summary": q_repo.summarize_session(session_id),
            "generated_new": False,
        }

    skills: list[str] = []
    for doc_id in [session.get("resume_doc_id"), session.get("jd_doc_id"), *(session.get("notes_doc_ids") or [])]:
        if doc_id:
            doc = d_repo.get_by_id(doc_id)
            if doc:
                skills.extend(doc.get("extracted_skills", []))

    mcqs = generate_mcqs(target_role=session["target_role"], count=payload.count, doc_skills=skills)
    created = q_repo.insert_batch(session_id, mcqs, time_limit_sec=payload.time_limit_sec)
    return {
        "session_id": session_id,
        "questions": created,
        "summary": q_repo.summarize_session(session_id),
        "generated_new": True,
    }


@router.get("/sessions/{session_id}")
def get_quiz(session_id: str, request: Request) -> dict[str, Any]:
    q_repo = QuizRepository(request.app.state.settings.db_path)
    return {
        "session_id": session_id,
        "questions": q_repo.list_by_session(session_id),
        "summary": q_repo.summarize_session(session_id),
    }


@router.post("/sessions/{session_id}/answer")
def submit_quiz_answer(
    session_id: str,
    payload: QuizAnswerRequest,
    request: Request,
) -> dict[str, Any]:
    q_repo = QuizRepository(request.app.state.settings.db_path)
    updated = q_repo.submit_answer(
        session_id=session_id,
        attempt_id=payload.attempt_id,
        selected_option_index=payload.selected_option_index,
        timed_out=payload.timed_out,
        time_taken_ms=payload.time_taken_ms,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Quiz question not found.")
    return {
        "attempt": updated,
        "summary": q_repo.summarize_session(session_id),
    }
