"""CRUD repository for document_chunks mapped to the local FAISS vector index."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from app.db.connection import db_session
from app.services.rag.chunker import TextChunk


class ChunksRepository:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def bulk_insert(self, doc_id: str, chunks: list[TextChunk]) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        with db_session(self.db_path) as conn:
            for chunk in chunks:
                cid = str(uuid.uuid4())
                conn.execute(
                    """
                    INSERT INTO document_chunks (
                        id, document_id, chunk_index, page_or_section, content, token_estimate
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        cid,
                        doc_id,
                        chunk.chunk_index,
                        chunk.page_or_section,
                        chunk.content,
                        chunk.token_estimate,
                    ),
                )
                rows.append(
                    {
                        "id": cid,
                        "document_id": doc_id,
                        "chunk_index": chunk.chunk_index,
                        "page_or_section": chunk.page_or_section,
                        "content": chunk.content,
                        "token_estimate": chunk.token_estimate,
                        "faiss_vector_id": None,
                    }
                )
        return rows

    def update_faiss_ids(self, pairs: list[tuple[str, int]]) -> None:
        if not pairs:
            return
        with db_session(self.db_path) as conn:
            # Clear conflicting IDs first when rebuilding
            conn.executemany(
                "UPDATE document_chunks SET faiss_vector_id = NULL WHERE id = ?",
                [(cid,) for cid, _ in pairs],
            )
            conn.executemany(
                "UPDATE document_chunks SET faiss_vector_id = ? WHERE id = ?",
                [(vid, cid) for cid, vid in pairs],
            )

    def list_by_document(self, doc_id: str) -> list[dict[str, Any]]:
        with db_session(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT id, document_id, chunk_index, page_or_section, content, token_estimate, faiss_vector_id
                FROM document_chunks
                WHERE document_id = ?
                ORDER BY chunk_index ASC
                """,
                (doc_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def list_ids_by_document(self, doc_id: str) -> list[str]:
        with db_session(self.db_path) as conn:
            rows = conn.execute(
                "SELECT id FROM document_chunks WHERE document_id = ?",
                (doc_id,),
            ).fetchall()
        return [r["id"] for r in rows]

    def list_ids_filtered(
        self,
        *,
        doc_ids: list[str] | None = None,
        doc_roles: list[str] | None = None,
    ) -> set[str]:
        clauses: list[str] = []
        params: list[Any] = []
        if doc_ids:
            placeholders = ",".join("?" for _ in doc_ids)
            clauses.append(f"c.document_id IN ({placeholders})")
            params.extend(doc_ids)
        if doc_roles:
            placeholders = ",".join("?" for _ in doc_roles)
            clauses.append(f"d.doc_role IN ({placeholders})")
            params.extend(doc_roles)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT c.id
            FROM document_chunks c
            JOIN documents d ON d.id = c.document_id
            {where}
        """
        with db_session(self.db_path) as conn:
            rows = conn.execute(sql, params).fetchall()
        return {r["id"] for r in rows}

    def get_by_ids_with_doc(self, chunk_ids: list[str]) -> dict[str, dict[str, Any]]:
        if not chunk_ids:
            return {}
        placeholders = ",".join("?" for _ in chunk_ids)
        with db_session(self.db_path) as conn:
            rows = conn.execute(
                f"""
                SELECT c.id, c.document_id, c.chunk_index, c.page_or_section, c.content,
                       d.file_name, d.doc_role
                FROM document_chunks c
                JOIN documents d ON d.id = c.document_id
                WHERE c.id IN ({placeholders})
                """,
                chunk_ids,
            ).fetchall()
        return {r["id"]: dict(r) for r in rows}

    def get_concatenated_text(self, doc_id: str) -> str:
        with db_session(self.db_path) as conn:
            rows = conn.execute(
                "SELECT content FROM document_chunks WHERE document_id = ? ORDER BY chunk_index ASC",
                (doc_id,),
            ).fetchall()
        return "\n\n".join(r["content"] for r in rows)

    def delete_by_document(self, doc_id: str) -> list[str]:
        ids = self.list_ids_by_document(doc_id)
        if ids:
            with db_session(self.db_path) as conn:
                conn.execute("DELETE FROM document_chunks WHERE document_id = ?", (doc_id,))
        return ids

    def list_all_for_rebuild(self) -> list[dict[str, Any]]:
        with db_session(self.db_path) as conn:
            rows = conn.execute(
                "SELECT id, document_id, content FROM document_chunks ORDER BY document_id, chunk_index"
            ).fetchall()
        return [dict(r) for r in rows]

    def count_all(self) -> int:
        with db_session(self.db_path) as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM document_chunks").fetchone()
        return int(row["cnt"]) if row else 0
