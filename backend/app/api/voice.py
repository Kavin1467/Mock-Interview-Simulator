"""Local Voice TTS (pyttsx3 SAPI5) and STT (faster-whisper) endpoints."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field

from app.services.llm.provider import is_ollama_available

router = APIRouter(prefix="/api/voice", tags=["voice"])


class SpeakRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    rate: int = Field(default=175, ge=100, le=260)


@router.get("/status")
def voice_status(request: Request) -> dict[str, Any]:
    tts = request.app.state.tts_service
    stt = request.app.state.stt_service
    return {
        "tts_available": tts.is_available,
        "tts_speaking": tts.is_speaking,
        "stt": stt.status(),
        "ollama_available": is_ollama_available(),
    }


@router.post("/speak")
def speak(payload: SpeakRequest, request: Request) -> dict[str, Any]:
    ok = request.app.state.tts_service.speak(payload.text, rate=payload.rate)
    return {"queued": ok, "available": request.app.state.tts_service.is_available}


@router.post("/stop-speech")
def stop_speech(request: Request) -> dict[str, bool]:
    request.app.state.tts_service.stop()
    return {"stopped": True}


@router.post("/transcribe")
async def transcribe_audio(
    request: Request,
    file: UploadFile = File(...),
    model_size: str = Form("tiny"),
    allow_download: bool = Form(False),
) -> dict[str, Any]:
    raw = await file.read()
    suffix = Path(file.filename or "audio.wav").suffix or ".wav"
    try:
        return request.app.state.stt_service.transcribe_bytes(
            raw,
            suffix=suffix,
            model_size=model_size,
            allow_download=allow_download,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
