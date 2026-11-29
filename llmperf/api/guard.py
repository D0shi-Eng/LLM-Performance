"""وسيط الأمان: Host و Origin محليان، ورمز الجلسة إلزامي على /api."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response

from llmperf.api.errors import error
from llmperf.api.security import check_host, check_origin, token_matches

TOKEN_HEADER = "X-LLMPerf-Token"


def security_headers(port: int) -> dict[str, str]:
    """دفاع إضافي: لا سكربتات أو اتصالات إلا من الأداة نفسها، ولا تضمين في إطار."""
    sockets = " ".join(f"ws://{host}:{port}" for host in ("127.0.0.1", "localhost"))
    policy = "; ".join(
        (
            "default-src 'self'",
            "script-src 'self'",
            # React وuPlot يضبطان التنسيق عبر خاصية style؛ لا سكربتات مضمّنة مسموحة
            "style-src 'self' 'unsafe-inline'",
            "img-src 'self' data: blob:",
            "font-src 'self' data:",
            f"connect-src 'self' {sockets}",
            "object-src 'none'",
            "base-uri 'none'",
            "form-action 'none'",
            "frame-ancestors 'none'",
        )
    )
    return {
        "Content-Security-Policy": policy,
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Cross-Origin-Opener-Policy": "same-origin",
    }


def install_guard(app: FastAPI, token: str, port: int) -> None:
    headers = security_headers(port)

    @app.middleware("http")
    async def guard(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await _checked(request, call_next)
        response.headers.update(headers)
        return response

    async def _checked(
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
