"""Hybrid LLM provider adapter: Optional Gemini API / Local Ollama / Deterministic Offline Rules."""

from __future__ import annotations

import json
import logging
import urllib.request
from typing import Any

logger = logging.getLogger(__name__)


def is_ollama_available(base_url: str = "http://127.0.0.1:11434") -> bool:
    try:
        req = urllib.request.Request(f"{base_url.rstrip('/')}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=0.6) as resp:
            return resp.status == 200
    except Exception:
        return False


def generate_with_ollama(
    prompt: str,
    *,
    model: str = "llama3.2",
    base_url: str = "http://127.0.0.1:11434",
    timeout: float = 12.0,
) -> str | None:
    try:
        body = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode("utf-8")
        req = urllib.request.Request(
            f"{base_url.rstrip('/')}/api/generate",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            text = (data.get("response") or "").strip()
            return text or None
    except Exception as exc:
        logger.debug("Ollama call skipped (%s)", exc)
        return None


def generate_with_gemini(
    prompt: str,
    *,
    api_key: str,
    model: str = "gemini-2.0-flash",
    timeout: float = 12.0,
) -> str | None:
    if not api_key:
        return None
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        payload: dict[str, Any] = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.4, "maxOutputTokens": 400},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            candidates = data.get("candidates") or []
            if candidates:
                parts = candidates[0].get("content", {}).get("parts") or []
                if parts:
                    return str(parts[0].get("text", "")).strip() or None
    except Exception as exc:
        logger.debug("Gemini call skipped (%s)", exc)
    return None
