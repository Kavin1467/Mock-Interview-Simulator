"""Interview session creation, listing, lookup, and deletion API."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request

from app.db.repositories.documents_repo import DocumentsRepository
from app.db.repositories.sessions_repo import SessionsRepository
from app.schemas.models import SessionCreate, SessionOut

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def _sessions_repo(request: Request) -> SessionsRepository:
    return SessionsRepository(request.app.state.settings.db_path)


def _docs_repo(request: Request) -> DocumentsRepository:
    return DocumentsRepository(request.app.state.settings.db_path)


@router.get("", response_model=list[SessionOut])
def list_sessions(request: Request) -> list[dict[str, Any]]:
    return _sessions_repo(request).list_all()


@router.get("/{session_id}", response_model=SessionOut)
def get_session(session_id: str, request: Request) -> dict[str, Any]:
    item = _sessions_repo(request).get_by_id(session_id)
    if not item:
        raise HTTPException(status_code=404, detail="Session not found.")
    return item


@router.post("", response_model=SessionOut, status_code=201)
def create_session(payload: SessionCreate, request: Request) -> dict[str, Any]:
    docs_repo = _docs_repo(request)
    if payload.resume_doc_id and not docs_repo.get_by_id(payload.resume_doc_id):
        raise HTTPException(status_code=400, detail="Referenced resume document was not found.")
    if payload.jd_doc_id and not docs_repo.get_by_id(payload.jd_doc_id):
        raise HTTPException(status_code=400, detail="Referenced job description document was not found.")
    for note_id in payload.notes_doc_ids:
        if not docs_repo.get_by_id(note_id):
            raise HTTPException(status_code=400, detail=f"Referenced notes document '{note_id}' was not found.")

    return _sessions_repo(request).create(
        title=payload.title.strip(),
        mode=payload.mode,
        target_role=payload.target_role.strip(),
        difficulty=payload.difficulty,
        resume_doc_id=payload.resume_doc_id,
        jd_doc_id=payload.jd_doc_id,
        notes_doc_ids=payload.notes_doc_ids,
        camera_enabled=payload.camera_enabled,
        voice_enabled=payload.voice_enabled,
        llm_provider_used=payload.llm_provider_used,
        consent_accepted_at=payload.consent_accepted_at,
    )


@router.delete("/{session_id}")
def delete_session(session_id: str, request: Request) -> dict[str, Any]:
    ok = _sessions_repo(request).delete(session_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"deleted": True, "id": session_id}
