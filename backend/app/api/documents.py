"""Document upload, Phase 2 RAG ingestion, chunk inspection, role tagging, and deletion API."""

from __future__ import annotations

import hashlib
import re
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile

from app.config import MAX_UPLOAD_BYTES, SUPPORTED_DOC_EXTENSIONS
from app.db.repositories.chunks_repo import ChunksRepository
from app.db.repositories.documents_repo import DocumentsRepository
from app.schemas.models import ChunkOut, DocRole, DocumentOut, DocumentRoleUpdate
from app.services.rag.parser import DocumentParseError

router = APIRouter(prefix="/api/documents", tags=["documents"])

VALID_ROLES = {"resume", "job_description", "project_report", "study_notes"}


def _safe_filename(raw_name: str) -> str:
    base = Path(raw_name).name
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", base).strip()
    return cleaned or "document"


def _repo(request: Request) -> DocumentsRepository:
    return DocumentsRepository(request.app.state.settings.db_path)


def _chunks_repo(request: Request) -> ChunksRepository:
    return ChunksRepository(request.app.state.settings.db_path)


@router.get("", response_model=list[DocumentOut])
def list_documents(
    request: Request,
    doc_role: DocRole | None = Query(default=None),
) -> list[dict[str, Any]]:
    return _repo(request).list_all(doc_role=doc_role)


@router.post("/upload", response_model=DocumentOut, status_code=201)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    doc_role: str = Form(...),
) -> dict[str, Any]:
    if doc_role not in VALID_ROLES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid document role '{doc_role}'. Must be one of: {', '.join(sorted(VALID_ROLES))}.",
        )

    original_name = _safe_filename(file.filename or "")
    ext = Path(original_name).suffix.lower()
    if ext not in SUPPORTED_DOC_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext or 'none'}'. Supported formats: .pdf, .docx, .txt, .md.",
        )

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds the maximum allowed size of {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
        )

    sha256_hash = hashlib.sha256(content).hexdigest()
    repo = _repo(request)
    duplicate = repo.get_by_sha256(sha256_hash)
    if duplicate:
        raise HTTPException(
            status_code=409,
            detail=f"This exact file is already uploaded as '{duplicate['file_name']}' ({duplicate['doc_role']}).",
        )

    settings = request.app.state.settings
    stored_file = settings.uploads_dir / f"{uuid.uuid4().hex}{ext}"
    stored_file.write_bytes(content)

    doc = repo.create(
        file_name=original_name,
        file_ext=ext,
        file_size_bytes=len(content),
        sha256_hash=sha256_hash,
        doc_role=doc_role,
        stored_path=str(stored_file),
        status="processing",
    )

    try:
        indexed = request.app.state.rag.ingest_content(
            doc_id=doc["id"],
            file_ext=ext,
            doc_role=doc_role,
            content=content,
        )
        return indexed
    except DocumentParseError as exc:
        # Clean up invalid upload record + disk copy so users can fix and re-upload cleanly
        repo.delete(doc["id"])
        if stored_file.exists():
            try:
                stored_file.unlink()
            except OSError:
                pass
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to index document: {exc}") from exc


@router.get("/{doc_id}/chunks", response_model=list[ChunkOut])
def get_document_chunks(doc_id: str, request: Request) -> list[dict[str, Any]]:
    if not _repo(request).get_by_id(doc_id):
        raise HTTPException(status_code=404, detail="Document not found.")
    return _chunks_repo(request).list_by_document(doc_id)


@router.post("/{doc_id}/reindex", response_model=DocumentOut)
def reindex_document(doc_id: str, request: Request) -> dict[str, Any]:
    try:
        return request.app.state.rag.reindex_document(doc_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DocumentParseError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.patch("/{doc_id}", response_model=DocumentOut)
def update_document_role(
    doc_id: str,
    payload: DocumentRoleUpdate,
    request: Request,
) -> dict[str, Any]:
    updated = _repo(request).update_role(doc_id, payload.doc_role)
    if not updated:
        raise HTTPException(status_code=404, detail="Document not found.")
    return updated


@router.delete("/{doc_id}")
def delete_document(doc_id: str, request: Request) -> dict[str, Any]:
    rag = request.app.state.rag
    existing = _repo(request).get_by_id(doc_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Document not found.")

    removed_vectors = rag.remove_document_vectors(doc_id)
    _repo(request).delete(doc_id)

    stored_path = existing.get("stored_path")
    if stored_path:
        path = Path(stored_path)
        if path.exists():
            try:
                path.unlink()
            except OSError:
                pass

    return {"deleted": True, "id": doc_id, "removed_vectors": removed_vectors}
