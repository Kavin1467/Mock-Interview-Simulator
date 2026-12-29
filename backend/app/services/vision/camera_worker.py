"""Background OpenCV webcam capture worker emitting ~500ms behavior telemetry snapshots."""

from __future__ import annotations

import logging
import sys
import threading
import time
from typing import Any

from app.db.repositories.behavior_repo import BehaviorRepository
from app.services.vision.face_analyzer import FaceBehaviorAnalyzer

logger = logging.getLogger(__name__)


class BehaviorCameraWorker:
    """Runs OpenCV capture + MediaPipe/Haar analysis on a daemon thread (frames stay in RAM)."""

    def __init__(self, db_path, models_dir, sample_interval_sec: float = 0.5) -> None:
        self.db_path = db_path
        self.models_dir = models_dir
        self.sample_interval_sec = sample_interval_sec
        self.repo = BehaviorRepository(db_path)

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._analyzer: FaceBehaviorAnalyzer | None = None
        self._session_id: str | None = None
        self._question_id: str | None = None
        self._camera_index = 0
        self._started_at = 0.0
        self._error: str | None = None
        self._latest_sample: dict[str, Any] | None = None
        self._backend_name = "not_started"

    def is_running(self) -> bool:
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    def status(self) -> dict[str, Any]:
        with self._lock:
            running = self._thread is not None and self._thread.is_alive()
            return {
                "running": running,
                "session_id": self._session_id,
                "question_id": self._question_id,
                "camera_index": self._camera_index,
                "analyzer_backend": self._backend_name,
                "error": self._error,
                "latest_sample": self._latest_sample,
            }

    def set_active_question(self, question_id: str | None) -> None:
        with self._lock:
            self._question_id = question_id

    def start(self, *, session_id: str | None = None, question_id: str | None = None, camera_index: int = 0) -> dict[str, Any]:
        self.stop()
        with self._lock:
            self._session_id = session_id
            self._question_id = question_id
            self._camera_index = camera_index
            self._error = None
            self._latest_sample = None
            self._started_at = time.monotonic()
            self._stop_event.clear()
            self._thread = threading.Thread(target=self._run_loop, name="behavior-camera-worker", daemon=True)
            self._thread.start()
        return self.status()

    def stop(self) -> dict[str, Any]:
        with self._lock:
            thread = self._thread
            session_id = self._session_id
        self._stop_event.set()
        if thread is not None and thread.is_alive():
            thread.join(timeout=2.5)
        with self._lock:
            self._thread = None
        summary = self.repo.summarize_session(session_id) if session_id else None
        return {"stopped": True, "session_id": session_id, "summary": summary}

    def ingest_external_sample(self, *, session_id: str | None, question_id: str | None, sample: dict[str, Any]) -> dict[str, Any]:
        """Store & expose a sample directly (used by unit tests or external frame pipelines)."""
        with self._lock:
            self._latest_sample = sample
        if session_id:
            self.repo.insert_sample(session_id=session_id, question_id=question_id, sample=sample)
        return sample

    def _run_loop(self) -> None:
        try:
            import cv2
        except ImportError:
            with self._lock:
                self._error = "OpenCV (cv2) is not installed on the sidecar."
            return

        analyzer = FaceBehaviorAnalyzer(models_dir=self.models_dir)
        with self._lock:
            self._analyzer = analyzer
            self._backend_name = analyzer.backend_name

        # Use DirectShow on Windows for fast camera open & clean LED release
        cap = (
            cv2.VideoCapture(self._camera_index, cv2.CAP_DSHOW)
            if sys.platform == "win32"
            else cv2.VideoCapture(self._camera_index)
        )
        if not cap.isOpened():
            with self._lock:
                self._error = "Camera is unavailable or already in use by another application."
            analyzer.close()
            cap.release()
            return

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_FPS, 15)

        last_emit = 0.0
        try:
            while not self._stop_event.is_set():
                ok, frame = cap.read()
                if not ok or frame is None:
                    with self._lock:
                        self._error = "Failed to read frame from webcam."
                    time.sleep(0.2)
                    continue

                now = time.monotonic()
                if now - last_emit >= self.sample_interval_sec:
                    last_emit = now
                    ts_ms = int((now - self._started_at) * 1000)
                    sample_dict = analyzer.analyze_frame(frame, ts_ms).to_dict()
                    with self._lock:
                        self._latest_sample = sample_dict
                        self._error = None
                        sid = self._session_id
                        qid = self._question_id
                    if sid:
                        try:
                            self.repo.insert_sample(session_id=sid, question_id=qid, sample=sample_dict)
                        except Exception as exc:
                            logger.warning("Failed to persist behavior sample: %s", exc)
                else:
                    time.sleep(0.04)
        finally:
            cap.release()
            analyzer.close()
            with self._lock:
                self._analyzer = None
