"""Post-interview analytics dashboard, history trends, and PDF report export API."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from app.db.repositories.reports_repo import ReportsRepository
from app.services.reports.analytics_builder import build_session_analytics
from app.services.reports.pdf_exporter import export_session_pdf

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/history-trends")
def history_trends(request: Request) -> dict[str, Any]:
    repo = ReportsRepository(request.app.state.settings.db_path)
    return {"trends": repo.list_history_trends()}


@router.get("/sessions/{session_id}")
def get_session_analytics(session_id: str, request: Request) -> dict[str, Any]:
    try:
        return build_session_analytics(
            session_id=session_id,
            db_path=request.app.state.settings.db_path,
            rag=request.app.state.rag,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/sessions/{session_id}/export-pdf")
def export_pdf(session_id: str, request: Request) -> dict[str, Any]:
    settings = request.app.state.settings
    try:
        analytics = build_session_analytics(
            session_id=session_id,
            db_path=settings.db_path,
            rag=request.app.state.rag,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    fallback = settings.data_dir / "reports"
    result = export_session_pdf(analytics, fallback_dir=fallback)
    ReportsRepository(settings.db_path).set_pdf_path(session_id, result["pdf_path"])
    return result


@router.get("/sessions/{session_id}/download-pdf")
def download_pdf(session_id: str, request: Request):
    report = ReportsRepository(request.app.state.settings.db_path).get_by_session(session_id)
    if not report or not report.get("pdf_path"):
        raise HTTPException(status_code=404, detail="No exported PDF found for this session yet.")
    path = Path(report["pdf_path"])
    if not path.exists():
        raise HTTPException(status_code=404, detail="Exported PDF file is missing on disk.")
    return FileResponse(path, media_type="application/pdf", filename=path.name)
