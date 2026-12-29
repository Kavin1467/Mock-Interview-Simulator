"""Phase 1 backend verification tests."""

from __future__ import annotations

import io
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

TOKEN = "test-sidecar-token-123"


def _make_client(tmp_path: Path, auth_token: str = TOKEN) -> tuple[TestClient, Settings]:
    settings = Settings(data_dir=tmp_path, auth_token=auth_token)
    app = create_app(settings=settings)
    return TestClient(app), settings


def _make_valid_docx_bytes() -> bytes:
    from docx import Document as DocxDocument

    doc = DocxDocument()
    doc.add_paragraph("Phase 1 sample study notes covering REST APIs and SQLite.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_health_exempt_and_all_9_tables_created(tmp_path: Path) -> None:
    client, settings = _make_client(tmp_path)
    with client:
        res = client.get("/api/health")
        assert res.status_code == 200
        assert res.json()["status"] == "ok"
        assert res.json()["db_initialized"] is True

        conn = sqlite3.connect(settings.db_path)
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        conn.close()

        expected = {
            "documents",
            "document_chunks",
            "sessions",
            "questions",
            "responses",
            "quiz_attempts",
            "code_submissions",
            "behavioral_metrics",
            "final_reports",
        }
        assert expected.issubset(tables)


def test_auth_token_enforced(tmp_path: Path) -> None:
    client, _ = _make_client(tmp_path)
    with client:
        assert client.get("/api/documents").status_code == 401
        assert client.get("/api/documents", headers={"X-Sidecar-Token": "wrong"}).status_code == 401
        assert client.get("/api/documents", headers={"X-Sidecar-Token": TOKEN}).status_code == 200


def test_document_upload_dedup_retag_and_delete(tmp_path: Path) -> None:
    client, _ = _make_client(tmp_path)
    headers = {"X-Sidecar-Token": TOKEN}
    with client:
        # Upload TXT resume
        res = client.post(
            "/api/documents/upload",
            headers=headers,
            files={"file": ("resume.txt", b"Python FastAPI React SQLite experience", "text/plain")},
            data={"doc_role": "resume"},
        )
        assert res.status_code == 201
        doc = res.json()
        assert doc["doc_role"] == "resume"
        assert doc["extracted_metadata"]["word_count"] == 5

        # Duplicate SHA-256 rejected with 409
        dup = client.post(
            "/api/documents/upload",
            headers=headers,
            files={"file": ("resume_copy.txt", b"Python FastAPI React SQLite experience", "text/plain")},
            data={"doc_role": "resume"},
        )
        assert dup.status_code == 409

        # Upload DOCX study notes
        res_docx = client.post(
            "/api/documents/upload",
            headers=headers,
            files={
                "file": (
                    "notes.docx",
                    _make_valid_docx_bytes(),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
            data={"doc_role": "study_notes"},
        )
        assert res_docx.status_code == 201

        # Reject invalid extension
        bad_ext = client.post(
            "/api/documents/upload",
            headers=headers,
            files={"file": ("script.exe", b"MZ...", "application/octet-stream")},
            data={"doc_role": "resume"},
        )
        assert bad_ext.status_code == 400

        # Reject encrypted PDF
        enc_pdf = client.post(
            "/api/documents/upload",
            headers=headers,
            files={"file": ("locked.pdf", b"%PDF-1.7\n1 0 obj << /Encrypt 2 0 R >>", "application/pdf")},
            data={"doc_role": "resume"},
        )
        assert enc_pdf.status_code == 422

        # Retag role
        patch = client.patch(
            f"/api/documents/{doc['id']}",
            headers=headers,
            json={"doc_role": "job_description"},
        )
        assert patch.status_code == 200
        assert patch.json()["doc_role"] == "job_description"

        # Delete
        deleted = client.delete(f"/api/documents/{doc['id']}", headers=headers)
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] is True


def test_session_create_list_and_capabilities(tmp_path: Path) -> None:
    client, _ = _make_client(tmp_path)
    headers = {"X-Sidecar-Token": TOKEN}
    with client:
        caps = client.get("/api/capabilities", headers=headers)
        assert caps.status_code == 200
        assert caps.json()["toolchains"]["python"]["available"] is True

        created = client.post(
            "/api/sessions",
            headers=headers,
            json={
                "title": "Software Dev Mock #1",
                "mode": "general_role",
                "target_role": "Software Developer",
                "difficulty": "intermediate",
                "camera_enabled": True,
                "voice_enabled": True,
            },
        )
        assert created.status_code == 201
        session_id = created.json()["id"]

        listed = client.get("/api/sessions", headers=headers)
        assert listed.status_code == 200
        assert any(s["id"] == session_id for s in listed.json())

        assert client.delete(f"/api/sessions/{session_id}", headers=headers).status_code == 200
