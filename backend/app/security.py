"""Constant-time token authentication middleware for local sidecar security."""

from __future__ import annotations

import hmac
from typing import Callable

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

EXEMPT_PATHS = {"/api/health", "/docs", "/openapi.json", "/redoc"}


class SidecarAuthMiddleware(BaseHTTPMiddleware):
    """Validates X-Sidecar-Token (or ?token= for WebSockets) when a token is configured."""

    def __init__(self, app: Callable, expected_token: str) -> None:
        super().__init__(app)
        self.expected_token = expected_token

    async def dispatch(self, request: Request, call_next: Callable):
        # Skip auth when running standalone in local dev without a token, or for exempt endpoints / CORS preflight
        if (
            not self.expected_token
            or request.method == "OPTIONS"
            or request.url.path in EXEMPT_PATHS
        ):
            return await call_next(request)

        provided = request.headers.get("X-Sidecar-Token") or request.query_params.get("token", "")
        if not provided or not hmac.compare_digest(provided, self.expected_token):
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid or missing sidecar authentication token."},
            )

        return await call_next(request)
