"""Thread-safe Windows SAPI5 Text-to-Speech service via pyttsx3 (zero extra model size)."""

from __future__ import annotations

import logging
import queue
import threading

logger = logging.getLogger(__name__)


class TtsService:
    """Runs pyttsx3 SAPI5 speech synthesis on a dedicated worker thread."""

    def __init__(self) -> None:
        self._queue: queue.Queue[tuple[str, int] | None] = queue.Queue()
        self._available = self._check_available()
        self._speaking = False
        self._stop_flag = threading.Event()
        self._thread: threading.Thread | None = None
        if self._available:
            self._thread = threading.Thread(target=self._worker, name="tts-sapi5-worker", daemon=True)
            self._thread.start()

    @staticmethod
    def _check_available() -> bool:
        try:
            import importlib.util

            return importlib.util.find_spec("pyttsx3") is not None
        except Exception:
            return False

    @property
    def is_available(self) -> bool:
        return self._available

    @property
    def is_speaking(self) -> bool:
        return self._speaking

    def speak(self, text: str, rate: int = 175) -> bool:
        clean = text.strip()
        if not self._available or not clean:
            return False
        self.stop()
        self._stop_flag.clear()
        self._queue.put((clean, max(100, min(260, rate))))
        return True

    def stop(self) -> None:
        self._stop_flag.set()
        # Drain pending items
        while True:
            try:
                item = self._queue.get_nowait()
                if item is None:
                    break
            except queue.Empty:
                break

    def shutdown(self) -> None:
        self.stop()
        self._queue.put(None)

    def _worker(self) -> None:
        while True:
            item = self._queue.get()
            if item is None:
                break
            text, rate = item
            if self._stop_flag.is_set():
                continue
            self._speaking = True
            try:
                import pyttsx3

                engine = pyttsx3.init()
                engine.setProperty("rate", rate)
                engine.say(text)
                engine.runAndWait()
                engine.stop()
            except Exception as exc:
                logger.warning("pyttsx3 SAPI5 playback failed: %s", exc)
            finally:
                self._speaking = False
