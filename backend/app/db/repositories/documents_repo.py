"""CRUD repository for the documents table."""

from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any

from app.db.connection import db_session


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "file_name": row["file_name"],
        "file_ext": row["file_ext"],
        "file_size_bytes": row["file_size_bytes"],
        "sha256_hash": row["sha256_hash"],
        "doc_role": row["doc_role"],
        "stored_path": row["stored_path"],
        "page_count": row["page_count"],
        "chunk_count": row["chunk_count"],
        "status": row["status"],
        "error_message": row["error_message"],
        "extracted_skills": json.loads(row["extracted_skills_json"] or "[]"),
        "extracted_metadata": json.loads(row["extracted_metadata_json"] or "{}"),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


class DocumentsRepository:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def list_all(self, doc_role: str | None = None) -> list[dict[str, Any]]:
        with db_session(self.db_path) as conn:
            if doc_role:
                rows = conn.execute(
                    "SELECT * FROM documents WHERE doc_role = ? ORDER BY created_at DESC",
                    (doc_role,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM documents ORDER BY created_at DESC"
                ).fetchall()
        return [_row_to_dict(r) for r in rows]

    def get_by_id(self, doc_id: str) -> dict[str, Any] | None:
        with db_session(self.db_path) as conn:
            row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        return _row_to_dict(row) if row else None

    def get_by_sha256(self, sha256_hash: str) -> dict[str, Any] | None:
        with db_session(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM documents WHERE sha256_hash = ?", (sha256_hash,)
            ).fetchone()
        return _row_to_dict(row) if row else None

    def create(
        self,
        *,
        file_name: str,
        file_ext: str,
        file_size_bytes: int,
        sha256_hash: str,
        doc_role: str,
        stored_path: str,
        page_count: int | None = None,
        status: str = "uploaded",
        error_message: str | None = None,
        extracted_metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        doc_id = str(uuid.uuid4())
        meta_json = json.dumps(extracted_metadata or {})
        with db_session(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO documents (
                    id, file_name, file_ext, file_size_bytes, sha256_hash,
                    doc_role, stored_path, page_count, status, error_message,
                    extracted_metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc_id,
                    file_name,
                    file_ext,
                    file_size_bytes,
                    sha256_hash,
                    doc_role,
                    stored_path,
                    page_count,
                    status,
                    error_message,
                    meta_json,
                ),
            )
            row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        return _row_to_dict(row)

    def update_role(self, doc_id: str, doc_role: str) -> dict[str, Any] | None:
        with db_session(self.db_path) as conn:
            cur = conn.execute(
                """
                UPDATE documents
                SET doc_role = ?, updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                WHERE id = ?
                """,
                (doc_role, doc_id),
            )
            if cur.rowcount == 0:
                return None
            row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        return _row_to_dict(row) if row else None

    def mark_processing(self, doc_id: str) -> None:
        with db_session(self.db_path) as conn:
            conn.execute(
                """
                UPDATE documents
                SET status = 'processing', error_message = NULL,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                WHERE id = ?
                """,
                (doc_id,),
            )

    def mark_ready(
        self,
        doc_id: str,
        *,
        page_count: int | None,
        chunk_count: int,
        extracted_skills: list[str],
        extracted_metadata: dict[str, Any],
    ) -> dict[str, Any] | None:
        with db_session(self.db_path) as conn:
            conn.execute(
                """
                UPDATE documents
                SET status = 'ready',
                    error_message = NULL,
                    page_count = ?,
                    chunk_count = ?,
                    extracted_skills_json = ?,
                    extracted_metadata_json = ?,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                WHERE id = ?
                """,
                (
                    page_count,
                    chunk_count,
                    json.dumps(extracted_skills),
                    json.dumps(extracted_metadata),
                    doc_id,
                ),
            )
            row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        return _row_to_dict(row) if row else None

    def mark_failed(self, doc_id: str, error_message: str) -> None:
        with db_session(self.db_path) as conn:
            conn.execute(
                """
                UPDATE documents
                SET status = 'failed', error_message = ?,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                WHERE id = ?
                """,
                (error_message, doc_id),
            )

    def delete(self, doc_id: str) -> dict[str, Any] | None:
        existing = self.get_by_id(doc_id)
        if not existing:
            return None
        with db_session(self.db_path) as conn:
            conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        return existing
