"""Local RAG semantic search, Resume-to-JD skill gap analysis, and index management API."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request

from app.schemas.models import (
    RagSearchOut,
    RagSearchRequest,
    RagStatusOut,
    SkillGapOut,
    SkillGapRequest,
)

router = APIRouter(prefix="/api/rag", tags=["rag"])


@router.get("/status", response_model=RagStatusOut)
def rag_status(request: Request) -> dict[str, Any]:
    return request.app.state.rag.status()


@router.post("/search", response_model=RagSearchOut)
def rag_search(payload: RagSearchRequest, request: Request) -> dict[str, Any]:
    rag = request.app.state.rag
    hits = rag.search(
        payload.query,
        top_k=payload.top_k,
        doc_ids=payload.doc_ids,
        doc_roles=payload.doc_roles,
    )
    return {
        "query": payload.query,
        "hits": hits,
        "embedding_backend": rag.embedder.backend_name,
        "vector_store_backend": rag.vector_store.backend_name,
    }


@router.post("/skill-gap", response_model=SkillGapOut)
def skill_gap(payload: SkillGapRequest, request: Request) -> dict[str, Any]:
    try:
        return request.app.state.rag.analyze_skill_gap(
            payload.resume_doc_id,
            payload.jd_doc_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/rebuild")
def rebuild_index(request: Request) -> dict[str, Any]:
    return request.app.state.rag.rebuild_index()
