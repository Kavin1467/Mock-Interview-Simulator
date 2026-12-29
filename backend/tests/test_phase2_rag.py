"""Phase 2 RAG verification tests: PyMuPDF, python-docx, FAISS, semantic search & skill gap."""

from __future__ import annotations

import io
from pathlib import Path

import pymupdf
from docx import Document as DocxDocument
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

TOKEN = "phase2-test-token"


def _make_client(tmp_path: Path) -> TestClient:
    settings = Settings(data_dir=tmp_path, auth_token=TOKEN)
    return TestClient(create_app(settings=settings))


def _make_pdf_bytes(pages: list[str]) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), text)
    raw = doc.tobytes()
    doc.close()
    return raw


def _make_encrypted_pdf_bytes() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Secret resume content")
    raw = doc.tobytes(
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        user_pw="secret123",
        owner_pw="owner123",
    )
    doc.close()
    return raw


def _make_docx_bytes(heading: str, body: str) -> bytes:
    doc = DocxDocument()
    doc.add_heading(heading, level=1)
    doc.add_paragraph(body)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_pdf_docx_md_ingest_search_and_delete(tmp_path: Path) -> None:
    headers = {"X-Sidecar-Token": TOKEN}
    with _make_client(tmp_path) as client:
        # 1. Upload real multi-page PDF resume
        resume_pdf = _make_pdf_bytes([
            "Alice Developer. Skills: Python, FastAPI, Flask, React, PostgreSQL, SQLite, Docker, Git.",
            "Projects\nSmart Interviewer: Built REST APIs with Flask and Alembic database migrations.",
        ])
        r1 = client.post(
            "/api/documents/upload",
            headers=headers,
            files={"file": ("alice_resume.pdf", resume_pdf, "application/pdf")},
            data={"doc_role": "resume"},
        )
        assert r1.status_code == 201
        resume = r1.json()
        assert resume["status"] == "ready"
        assert resume["page_count"] == 2
        assert resume["chunk_count"] >= 2
        assert "Python" in resume["extracted_skills"]
        assert "FastAPI" in resume["extracted_skills"]
        assert "Flask" in resume["extracted_skills"]
        assert "Database Migrations" in resume["extracted_skills"]

        # 2. Upload real DOCX Job Description
        jd_docx = _make_docx_bytes(
            "Backend Engineer Job Description",
            "Required skills: Python, FastAPI, PostgreSQL, Docker, Kubernetes, AWS, System Design, REST API.",
        )
        r2 = client.post(
            "/api/documents/upload",
            headers=headers,
            files={
                "file": (
                    "backend_jd.docx",
                    jd_docx,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
            data={"doc_role": "job_description"},
        )
        assert r2.status_code == 201
        jd = r2.json()
        assert jd["status"] == "ready"
        assert "Kubernetes" in jd["extracted_skills"]
        assert "AWS" in jd["extracted_skills"]

        # 3. Upload Markdown study notes
        md_bytes = b"# Binary Trees\nDepth-first search visits children before siblings using a stack or recursion.\n\n# Hash Maps\nAverage O(1) lookup using hash functions and collision resolution."
        r3 = client.post(
            "/api/documents/upload",
            headers=headers,
            files={"file": ("dsa_notes.md", md_bytes, "text/markdown")},
            data={"doc_role": "study_notes"},
        )
        assert r3.status_code == 201
        notes = r3.json()
        assert notes["chunk_count"] >= 2

        # 4. RAG Status verifies FAISS vectors match DB chunks
        st = client.get("/api/rag/status", headers=headers)
        assert st.status_code == 200
        status = st.json()
        assert status["vector_store_backend"] == "faiss"
        assert status["vector_count"] == status["chunk_count_db"]
        assert status["vector_count"] >= 5

        # 5. Semantic search retrieves Flask migrations chunk first
        search = client.post(
            "/api/rag/search",
            headers=headers,
            json={"query": "Flask database migrations Alembic", "top_k": 3},
        )
        assert search.status_code == 200
        hits = search.json()["hits"]
        assert len(hits) >= 1
        assert hits[0]["file_name"] == "alice_resume.pdf"
        assert "migrations" in hits[0]["content"].lower()

        # 6. Role-filtered search isolates study notes
        filtered = client.post(
            "/api/rag/search",
            headers=headers,
            json={"query": "depth-first search binary tree", "doc_roles": ["study_notes"], "top_k": 3},
        )
        assert filtered.status_code == 200
        f_hits = filtered.json()["hits"]
        assert len(f_hits) >= 1
        assert all(h["doc_role"] == "study_notes" for h in f_hits)

        # 7. Resume-to-JD Skill Gap Analysis
        gap_res = client.post(
            "/api/rag/skill-gap",
            headers=headers,
            json={"resume_doc_id": resume["id"], "jd_doc_id": jd["id"]},
        )
        assert gap_res.status_code == 200
        gap = gap_res.json()
        assert 0 < gap["match_pct"] < 100
        assert "Python" in gap["matched_skills"]
        assert "FastAPI" in gap["matched_skills"]
        assert "Kubernetes" in gap["missing_skills"]
        assert "AWS" in gap["missing_skills"]

        # 8. Inspect chunks endpoint
        chunks_res = client.get(f"/api/documents/{resume['id']}/chunks", headers=headers)
        assert chunks_res.status_code == 200
        assert len(chunks_res.json()) == resume["chunk_count"]
        assert all(c["faiss_vector_id"] is not None for c in chunks_res.json())

        # 9. Deleting resume removes its vectors from FAISS
        before_vecs = status["vector_count"]
        del_res = client.delete(f"/api/documents/{resume['id']}", headers=headers)
        assert del_res.status_code == 200
        assert del_res.json()["removed_vectors"] == resume["chunk_count"]

        after_status = client.get("/api/rag/status", headers=headers).json()
        assert after_status["vector_count"] == before_vecs - resume["chunk_count"]

        # 10. Rebuild index stays consistent
        rb = client.post("/api/rag/rebuild", headers=headers)
        assert rb.status_code == 200
        assert rb.json()["vector_count"] == after_status["chunk_count_db"]


def test_encrypted_pdf_rejected_cleanly(tmp_path: Path) -> None:
    headers = {"X-Sidecar-Token": TOKEN}
    with _make_client(tmp_path) as client:
        locked = _make_encrypted_pdf_bytes()
        res = client.post(
            "/api/documents/upload",
            headers=headers,
            files={"file": ("locked.pdf", locked, "application/pdf")},
            data={"doc_role": "resume"},
        )
        assert res.status_code == 422
        assert "password" in res.json()["detail"].lower()
        # No stale row left behind
        assert client.get("/api/documents", headers=headers).json() == []
