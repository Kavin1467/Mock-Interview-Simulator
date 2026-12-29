"""Health, capabilities probing, and graceful shutdown endpoints."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
import threading
import time
from typing import Callable

from fastapi import APIRouter, Request

from app.schemas.models import CapabilitiesOut, HealthOut, ToolchainInfo

router = APIRouter(prefix="/api", tags=["system"])


def _probe_tool(cmd: str, version_arg: str = "--version") -> ToolchainInfo:
    exe = shutil.which(cmd)
    if not exe:
        return ToolchainInfo(available=False)
    try:
        res = subprocess.run(
            [exe, version_arg],
            capture_output=True,
            text=True,
            timeout=2.0,
            check=False,
        )
        out = (res.stdout or res.stderr or "").strip().splitlines()
        return ToolchainInfo(available=True, path=exe, version=out[0][:80] if out else None)
    except Exception:
        return ToolchainInfo(available=True, path=exe, version=None)


def _has_module(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


@router.get("/health", response_model=HealthOut)
def health(request: Request) -> HealthOut:
    settings = request.app.state.settings
    return HealthOut(
        status="ok",
        version=settings.app_version,
        phase="6",
        data_dir=str(settings.data_dir),
        db_initialized=settings.db_path.exists(),
    )


@router.get("/capabilities", response_model=CapabilitiesOut)
def capabilities() -> CapabilitiesOut:
    toolchains = {
        "python": ToolchainInfo(
            available=True,
            path=sys.executable,
            version=sys.version.split()[0],
        ),
        "java": _probe_tool("javac", "-version"),
        "cpp": _probe_tool("g++", "--version"),
        "javascript": _probe_tool("node", "--version"),
    }
    features = {
        "rag_pymupdf": _has_module("pymupdf") or _has_module("fitz"),
        "rag_docx": _has_module("docx"),
        "rag_embeddings": _has_module("sentence_transformers"),
        "rag_faiss": _has_module("faiss"),
        "vision_opencv": _has_module("cv2"),
        "vision_mediapipe": _has_module("mediapipe"),
        "voice_whisper": _has_module("faster_whisper"),
        "voice_tts": _has_module("pyttsx3"),
        "pdf_reportlab": _has_module("reportlab"),
    }
    return CapabilitiesOut(toolchains=toolchains, features=features)


@router.post("/shutdown")
def shutdown(request: Request) -> dict[str, str]:
    """Triggers a graceful sidecar exit after returning HTTP 200 to Electron."""
    worker = getattr(request.app.state, "behavior_worker", None)
    if worker is not None:
        worker.stop()
    shutdown_cb: Callable[[], None] | None = getattr(request.app.state, "shutdown_callback", None)

    def _trigger() -> None:
        time.sleep(0.15)
        if shutdown_cb:
            shutdown_cb()

    threading.Thread(target=_trigger, daemon=True).start()
    return {"status": "shutting_down"}
