"""Runtime configuration and local %APPDATA% directory management."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

SUPPORTED_DOC_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}
MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB per document


def default_data_dir() -> Path:
    env_dir = os.environ.get("MIS_DATA_DIR")
    if env_dir:
        return Path(env_dir)
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "MockInterviewSimulator"
    return Path.home() / ".mock_interview_simulator"


@dataclass
class Settings:
    data_dir: Path = field(default_factory=default_data_dir)
    host: str = "127.0.0.1"
    port: int = 8765
    auth_token: str = field(default_factory=lambda: os.environ.get("MIS_SIDECAR_TOKEN", ""))
    app_version: str = "0.1.0"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "interview_data.db"

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def vector_store_dir(self) -> Path:
        return self.data_dir / "vector_store"

    @property
    def models_dir(self) -> Path:
        return self.data_dir / "models"

    @property
    def temp_sandbox_dir(self) -> Path:
        return self.data_dir / "temp_sandbox"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    def ensure_directories(self) -> None:
        for directory in (
            self.data_dir,
            self.uploads_dir,
            self.vector_store_dir,
            self.models_dir,
            self.temp_sandbox_dir,
            self.logs_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)
