"""FastAPI application factory for the local AI sidecar."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Callable

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import analytics, behavior, coding, documents, health, interview, quiz, rag, sessions, voice
from app.config import Settings
from app.db.schema import init_database
from app.security import SidecarAuthMiddleware
from app.services.rag.pipeline import RagPipeline
from app.services.vision.camera_worker import BehaviorCameraWorker
from app.services.voice.stt_service import SttService
from app.services.voice.tts_service import TtsService


def create_app(
    settings: Settings | None = None,
    shutdown_callback: Callable[[], None] | None = None,
) -> FastAPI:
    cfg = settings or Settings()

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        cfg.ensure_directories()
        init_database(cfg.db_path)
        app_instance.state.rag = RagPipeline(cfg)
        app_instance.state.behavior_worker = BehaviorCameraWorker(cfg.db_path, cfg.models_dir)
        app_instance.state.tts_service = TtsService()
        app_instance.state.stt_service = SttService(cfg.models_dir)
        try:
            yield
        finally:
            app_instance.state.behavior_worker.stop()
            app_instance.state.tts_service.shutdown()

    app = FastAPI(
        title="Mock Interview Simulator AI Sidecar",
        version=cfg.app_version,
        lifespan=lifespan,
    )
    app.state.settings = cfg
    app.state.shutdown_callback = shutdown_callback

    # Allow local Vite dev server & Electron file:// origin
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "null",
        ],
        allow_origin_regex=r"^https?://(127\.0\.0\.1|localhost)(:\d+)?$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(SidecarAuthMiddleware, expected_token=cfg.auth_token)

    app.include_router(health.router)
    app.include_router(documents.router)
    app.include_router(rag.router)
    app.include_router(behavior.router)
    app.include_router(interview.router)
    app.include_router(voice.router)
    app.include_router(quiz.router)
    app.include_router(coding.router)
    app.include_router(analytics.router)
    app.include_router(sessions.router)

    return app


app = create_app()
