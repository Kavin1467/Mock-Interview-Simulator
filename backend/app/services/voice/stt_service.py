"""Local Speech-to-Text service backed by faster-whisper (tiny/base, CPU int8)."""

from __future__ import annotations

import importlib.util
import io
import logging
import tempfile
import threading
import wave
from pathlib import Path
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


def estimate_wav_duration_and_pause(wav_bytes: bytes) -> tuple[float, float]:
    """Compute audio duration (sec) and silence/pause ratio from uncompressed PCM WAV bytes."""
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            sampwidth = wf.getsampwidth()
            channels = wf.getnchannels()
            if rate <= 0 or frames <= 0:
                return 0.0, 0.0
            duration = frames / float(rate)
            raw = wf.readframes(frames)
            if sampwidth != 2:
                return round(duration, 2), 0.0
            samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
            if channels > 1:
                samples = samples.reshape(-1, channels).mean(axis=1)
            # 100 ms energy windows
            win = max(1, int(rate * 0.1))
            usable = (len(samples) // win) * win
            if usable == 0:
                return round(duration, 2), 0.0
            chunks = samples[:usable].reshape(-1, win)
            rms = np.sqrt(np.mean(chunks ** 2, axis=1))
            pause_ratio = float(np.mean(rms < 0.015))
            return round(duration, 2), round(pause_ratio, 3)
    except Exception:
        return 0.0, 0.0


class SttService:
    """Lazy-loading local faster-whisper transcriber cached in %APPDATA%\\...\\models\\faster-whisper."""

    def __init__(self, models_dir: Path, default_model: str = "tiny") -> None:
        self.models_dir = models_dir / "faster-whisper"
        self.default_model = default_model
        self._lock = threading.Lock()
        self._models: dict[str, Any] = {}
        self.models_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def is_installed() -> bool:
        return importlib.util.find_spec("faster_whisper") is not None

    def cached_models(self) -> list[str]:
        if not self.models_dir.exists():
            return []
        found: list[str] = []
        for name in ("tiny", "base", "small"):
            if any(self.models_dir.glob(f"*faster-whisper-{name}*")):
                found.append(name)
        return found

    def status(self) -> dict[str, Any]:
        cached = self.cached_models()
        return {
            "stt_installed": self.is_installed(),
            "default_model": self.default_model,
            "cached_models": cached,
            "ready_offline": len(cached) > 0,
            "models_dir": str(self.models_dir),
        }

    def _get_model(self, model_size: str, allow_download: bool = False):
        with self._lock:
            if model_size in self._models:
                return self._models[model_size]
            if not self.is_installed():
                raise RuntimeError("faster-whisper is not installed on the sidecar.")
            from faster_whisper import WhisperModel

            cached = model_size in self.cached_models()
            if not cached and not allow_download:
                raise RuntimeError(
                    f"Whisper '{model_size}' model is not downloaded yet. Download it in Settings or use typed/browser speech input."
                )

            model = WhisperModel(
                model_size,
                device="cpu",
                compute_type="int8",
                download_root=str(self.models_dir),
                local_files_only=not allow_download,
            )
            self._models[model_size] = model
            return model

    def transcribe_bytes(
        self,
        audio_bytes: bytes,
        *,
        suffix: str = ".wav",
        model_size: str | None = None,
        allow_download: bool = False,
    ) -> dict[str, Any]:
        if not audio_bytes:
            raise ValueError("Empty audio file uploaded.")
        duration, pause_ratio = (
            estimate_wav_duration_and_pause(audio_bytes) if suffix.lower() == ".wav" else (0.0, 0.0)
        )
        size = model_size or self.default_model
        model = self._get_model(size, allow_download=allow_download)

        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = Path(tmp.name)

        try:
            segments, info = model.transcribe(str(tmp_path), beam_size=1, vad_filter=True)
            text = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
            final_duration = round(float(getattr(info, "duration", 0.0) or duration), 2)
            return {
                "transcript": text,
                "duration_sec": final_duration,
                "pause_ratio": pause_ratio,
                "language": getattr(info, "language", "en"),
                "model_size": size,
            }
        finally:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
