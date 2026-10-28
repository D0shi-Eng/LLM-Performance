"""وسيط الأمان: Host و Origin محليان، ورمز الجلسة إلزامي على /api."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response

from llmperf.api.errors import error
from llmperf.api.security import check_host, check_origin, token_matches

TOKEN_HEADER = "X-LLMPerf-Token"


def install_guard(app: FastAPI, token: str, port: int) -> None:
    @app.middleware("http")
    async def guard(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if not check_host(request.headers.get("host"), port):
            return error("security.bad_host", 403)
        if not check_origin(request.headers.get("origin"), port):
            return error("security.bad_origin", 403)
        is_api = request.url.path.startswith("/api/")
        if is_api and not token_matches(token, request.headers.get(TOKEN_HEADER)):
            return error("auth.invalid_token", 401)
        return await call_next(request)
