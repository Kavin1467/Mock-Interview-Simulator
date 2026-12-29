"""Real-time behavior analyzer REST control & WebSocket telemetry stream (/ws/behavior)."""

from __future__ import annotations

import asyncio
import hmac
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from app.db.repositories.behavior_repo import BehaviorRepository

router = APIRouter(tags=["behavior"])


class BehaviorStartRequest(BaseModel):
    session_id: str | None = None
    question_id: str | None = None
    camera_index: int = Field(default=0, ge=0, le=5)


class BehaviorQuestionUpdate(BaseModel):
    question_id: str | None = None


@router.get("/api/behavior/status")
def behavior_status(request: Request) -> dict[str, Any]:
    return request.app.state.behavior_worker.status()


@router.post("/api/behavior/start")
def behavior_start(payload: BehaviorStartRequest, request: Request) -> dict[str, Any]:
    worker = request.app.state.behavior_worker
    return worker.start(
        session_id=payload.session_id,
        question_id=payload.question_id,
        camera_index=payload.camera_index,
    )


@router.post("/api/behavior/stop")
def behavior_stop(request: Request) -> dict[str, Any]:
    return request.app.state.behavior_worker.stop()


@router.post("/api/behavior/question")
def behavior_set_question(payload: BehaviorQuestionUpdate, request: Request) -> dict[str, Any]:
    worker = request.app.state.behavior_worker
    worker.set_active_question(payload.question_id)
    return {"ok": True, "question_id": payload.question_id}


@router.get("/api/behavior/sessions/{session_id}")
def behavior_session_timeline(
    session_id: str,
    request: Request,
    limit: int = Query(default=600, ge=1, le=5000),
) -> dict[str, Any]:
    repo = BehaviorRepository(request.app.state.settings.db_path)
    return {
        "session_id": session_id,
        "summary": repo.summarize_session(session_id),
        "samples": repo.list_by_session(session_id, limit=limit),
    }


@router.websocket("/ws/behavior")
async def ws_behavior(websocket: WebSocket) -> None:
    """Streams lightweight JSON behavioral telemetry every ~500ms."""
    settings = websocket.app.state.settings
    if settings.auth_token:
        provided = websocket.query_params.get("token") or websocket.headers.get("X-Sidecar-Token", "")
        if not provided or not hmac.compare_digest(provided, settings.auth_token):
            await websocket.close(code=1008, reason="Unauthorized")
            return

    await websocket.accept()
    worker = websocket.app.state.behavior_worker
    last_ts = -1

    try:
        while True:
            state = worker.status()
            sample = state.get("latest_sample")
            payload: dict[str, Any] = {
                "type": "behavior_telemetry",
                "running": state["running"],
                "analyzer_backend": state["analyzer_backend"],
                "error": state["error"],
                "sample": sample,
            }
            if sample is not None and sample.get("timestamp_ms") != last_ts:
                last_ts = int(sample["timestamp_ms"])
                await websocket.send_json(payload)
            elif not state["running"] or state["error"]:
                await websocket.send_json(payload)

            # Check non-blocking client messages (e.g., ping)
            try:
                msg = await asyncio.wait_for(websocket.receive_text(), timeout=0.5)
                if msg == "ping":
                    await websocket.send_json({"type": "pong"})
                elif msg == "stop":
                    worker.stop()
                    await websocket.send_json({"type": "stopped"})
            except asyncio.TimeoutError:
                pass
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
