"""High-level RAG orchestration pipeline tying parser, chunker, embedder, FAISS & SQLite together."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from app.config import Settings
from app.db.repositories.chunks_repo import ChunksRepository
from app.db.repositories.documents_repo import DocumentsRepository
from app.services.rag.chunker import chunk_document
from app.services.rag.embedder import EmbeddingService
from app.services.rag.parser import DocumentParseError, parse_document_bytes
from app.services.rag.skill_extractor import (
    compute_skill_gap,
    extract_skills,
    extract_structured_metadata,
)
from app.services.rag.vector_store import LocalVectorStore

logger = logging.getLogger(__name__)


class RagPipeline:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.docs_repo = DocumentsRepository(settings.db_path)
        self.chunks_repo = ChunksRepository(settings.db_path)
        self.embedder = EmbeddingService(settings.models_dir)
        self.vector_store = LocalVectorStore(settings.vector_store_dir, dimension=self.embedder.dimension)

    def ingest_content(
        self,
        *,
        doc_id: str,
        file_ext: str,
        doc_role: str,
        content: bytes,
    ) -> dict[str, Any]:
        """Parse, chunk, extract skills/metadata, embed, and persist vectors for a document."""
        self.docs_repo.mark_processing(doc_id)
        try:
            parsed = parse_document_bytes(file_ext, content)
            chunks = chunk_document(parsed)
            if not chunks:
                raise DocumentParseError("Document produced zero indexable text chunks.")

            full_text = parsed.full_text
            skills = extract_skills(full_text)
            metadata = extract_structured_metadata(doc_role, full_text, parsed.word_count, parsed.page_count)
            metadata["embedding_backend"] = self.embedder.backend_name

            # Remove any old vectors if re-indexing
            old_chunk_ids = self.chunks_repo.delete_by_document(doc_id)
            if old_chunk_ids:
                self.vector_store.remove_chunk_ids(old_chunk_ids)

            chunk_rows = self.chunks_repo.bulk_insert(doc_id, chunks)
            chunk_ids = [row["id"] for row in chunk_rows]
            chunk_texts = [row["content"] for row in chunk_rows]

            vectors = self.embedder.embed_texts(chunk_texts)
            metadata["embedding_backend"] = self.embedder.backend_name
            faiss_ids = self.vector_store.add_vectors(chunk_ids, vectors)
            self.chunks_repo.update_faiss_ids(list(zip(chunk_ids, faiss_ids)))

            updated = self.docs_repo.mark_ready(
                doc_id,
                page_count=parsed.page_count,
                chunk_count=len(chunk_rows),
                extracted_skills=skills,
                extracted_metadata=metadata,
            )
            return updated or {}
        except DocumentParseError as exc:
            self.docs_repo.mark_failed(doc_id, str(exc))
            raise
        except Exception as exc:
            logger.exception("Unexpected RAG ingestion failure for doc %s", doc_id)
            self.docs_repo.mark_failed(doc_id, f"Indexing failed: {exc}")
            raise

    def reindex_document(self, doc_id: str) -> dict[str, Any]:
        doc = self.docs_repo.get_by_id(doc_id)
        if not doc:
            raise FileNotFoundError("Document not found.")
        stored_path = doc.get("stored_path")
        if not stored_path or not Path(stored_path).exists():
            raise FileNotFoundError("Stored document file is missing on disk.")
        content = Path(stored_path).read_bytes()
        return self.ingest_content(
            doc_id=doc_id,
            file_ext=doc["file_ext"],
            doc_role=doc["doc_role"],
            content=content,
        )

    def remove_document_vectors(self, doc_id: str) -> int:
        chunk_ids = self.chunks_repo.list_ids_by_document(doc_id)
        if not chunk_ids:
            return 0
        return self.vector_store.remove_chunk_ids(chunk_ids)

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        doc_ids: list[str] | None = None,
        doc_roles: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        query = query.strip()
        if not query:
            return []

        allowed_chunk_ids: set[str] | None = None
        if doc_ids or doc_roles:
            allowed_chunk_ids = self.chunks_repo.list_ids_filtered(doc_ids=doc_ids, doc_roles=doc_roles)
            if not allowed_chunk_ids:
                return []

        q_vec = self.embedder.embed_query(query)
        raw_hits = self.vector_store.search(q_vec, top_k=top_k, allowed_chunk_ids=allowed_chunk_ids)
        if not raw_hits:
            return []

        hit_ids = [cid for cid, _ in raw_hits]
        chunk_map = self.chunks_repo.get_by_ids_with_doc(hit_ids)

        results: list[dict[str, Any]] = []
        for cid, score in raw_hits:
            row = chunk_map.get(cid)
            if not row:
                continue
            results.append(
                {
                    "chunk_id": cid,
                    "document_id": row["document_id"],
                    "file_name": row["file_name"],
                    "doc_role": row["doc_role"],
                    "page_or_section": row["page_or_section"],
                    "content": row["content"],
                    "score": round(score, 4),
                }
            )
        return results

    def analyze_skill_gap(self, resume_doc_id: str, jd_doc_id: str) -> dict[str, Any]:
        resume = self.docs_repo.get_by_id(resume_doc_id)
        jd = self.docs_repo.get_by_id(jd_doc_id)
        if not resume:
            raise ValueError("Resume document not found.")
        if not jd:
            raise ValueError("Job description document not found.")

        resume_text = self.chunks_repo.get_concatenated_text(resume_doc_id)
        jd_text = self.chunks_repo.get_concatenated_text(jd_doc_id)
        semantic_score = (
            self.embedder.cosine_similarity(resume_text[:4000], jd_text[:4000])
            if resume_text and jd_text
            else 0.0
        )

        gap = compute_skill_gap(
            resume.get("extracted_skills", []),
            jd.get("extracted_skills", []),
            semantic_match_score=semantic_score,
        )
        gap["resume_doc_id"] = resume_doc_id
        gap["resume_file_name"] = resume["file_name"]
        gap["jd_doc_id"] = jd_doc_id
        gap["jd_file_name"] = jd["file_name"]
        gap["embedding_backend"] = self.embedder.backend_name
        return gap

    def rebuild_index(self) -> dict[str, Any]:
        all_chunks = self.chunks_repo.list_all_for_rebuild()
        if not all_chunks:
            self.vector_store.clear_and_replace([], self.embedder.embed_texts([]))
            return {"rebuilt": True, "vector_count": 0, "backend": self.vector_store.backend_name}

        chunk_ids = [c["id"] for c in all_chunks]
        texts = [c["content"] for c in all_chunks]
        vectors = self.embedder.embed_texts(texts)
        new_vids = self.vector_store.clear_and_replace(chunk_ids, vectors)
        self.chunks_repo.update_faiss_ids(list(zip(chunk_ids, new_vids)))
        return {
            "rebuilt": True,
            "vector_count": len(new_vids),
            "vector_backend": self.vector_store.backend_name,
            "embedding_backend": self.embedder.backend_name,
        }

    def status(self) -> dict[str, Any]:
        vs = self.vector_store.stats()
        return {
            "embedding_backend": self.embedder.backend_name,
            "minilm_cached": self.embedder.is_minilm_cached(),
            "vector_store_backend": vs["backend"],
            "dimension": vs["dimension"],
            "vector_count": vs["vector_count"],
            "index_size_bytes": vs["index_size_bytes"],
            "chunk_count_db": self.chunks_repo.count_all(),
        }
