"""Standalone sidecar entry point (used both in dev and by PyInstaller)."""

from __future__ import annotations

import argparse
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

import uvicorn

from app.config import Settings, default_data_dir
from app.main import create_app


def configure_logging(logs_dir: Path) -> None:
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = logs_dir / "sidecar.log"
    handler = RotatingFileHandler(log_file, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8")
    formatter = logging.Formatter("[%(asctime)s] [%(levelname)s] %(name)s: %(message)s")
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Mock Interview Simulator FastAPI Sidecar")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (always loopback)")
    parser.add_argument("--port", type=int, default=8765, help="Bind port")
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=default_data_dir(),
        help="Local application data directory (%APPDATA%\\MockInterviewSimulator)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = Settings(host=args.host, port=args.port, data_dir=args.data_dir)
    settings.ensure_directories()
    configure_logging(settings.logs_dir)

    server_ref: dict[str, uvicorn.Server] = {}

    def request_shutdown() -> None:
        srv = server_ref.get("server")
        if srv is not None:
            srv.should_exit = True

    fastapi_app = create_app(settings=settings, shutdown_callback=request_shutdown)
    config = uvicorn.Config(
        app=fastapi_app,
        host=settings.host,
        port=settings.port,
        log_level="info",
        access_log=False,
    )
    server = uvicorn.Server(config)
    server_ref["server"] = server
    server.run()


if __name__ == "__main__":
    main()
