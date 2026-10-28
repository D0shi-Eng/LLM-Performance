"""تطبيق FastAPI: مسارات القياس والإعدادات وقناة WebSocket الحية."""

from __future__ import annotations

import asyncio
import contextlib
import io
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from llmperf.adapters.settings_store import Settings, SettingsStore
from llmperf.api.errors import error
from llmperf.api.security import check_host, check_origin, token_matches
from llmperf.domain.telemetry import sample_to_dict
from llmperf.services.telemetry_hub import TelemetryHub

TOKEN_HEADER = "X-LLMPerf-Token"
MAX_HISTORY_S = 900
WS_AUTH_TIMEOUT_S = 2.0
WS_CLOSE_UNAUTHORIZED = 4401
WS_CLOSE_FORBIDDEN = 4403


def create_app(
    hub: TelemetryHub,
    settings: SettingsStore,
    token: str,
    port: int,
    static_dir: Path | None,
    run_hub: bool = True,
) -> FastAPI:
    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        task = asyncio.create_task(hub.run()) if run_hub else None
        try:
            yield
        finally:
            if task is not None:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task

    app = FastAPI(
        title="LLM Performance Studio",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    _install_guard(app, token, port)
    _add_telemetry_routes(app, hub)
    _add_settings_routes(app, settings)
    _add_websocket(app, hub, token, port)
    if static_dir is not None and static_dir.is_dir():
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="ui")
    return app


def _install_guard(app: FastAPI, token: str, port: int) -> None:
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


def _add_telemetry_routes(app: FastAPI, hub: TelemetryHub) -> None:
    @app.get("/api/telemetry/latest")
    async def latest() -> Response:
        sample = hub.latest()
        if sample is None:
            return Response(status_code=204)
        return _json(sample_to_dict(sample))

    @app.get("/api/telemetry/history")
    async def history(seconds: int = 300) -> Response:
        if not 1 <= seconds <= MAX_HISTORY_S:
            return error("request.invalid_seconds", 422, min=1, max=MAX_HISTORY_S)
        return _json([sample_to_dict(s) for s in hub.history(seconds)])

    @app.get("/api/telemetry/export.csv")
    async def export_csv() -> Response:
        buffer = io.StringIO()
        hub.export_csv(buffer)
        return Response(
            buffer.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="llmperf-session.csv"'},
        )


def _add_settings_routes(app: FastAPI, store: SettingsStore) -> None:
    @app.get("/api/settings")
    async def read_settings() -> Response:
        return _json(asdict(store.load()))

    @app.put("/api/settings")
    async def write_settings(request: Request) -> Response:
        try:
            settings = Settings.from_mapping(await request.json())
        except ValueError:
            return error("settings.invalid", 422)
        store.save(settings)
        return _json(asdict(settings))


def _add_websocket(app: FastAPI, hub: TelemetryHub, token: str, port: int) -> None:
    @app.websocket("/ws")
    async def stream(websocket: WebSocket) -> None:
        if not (
            check_host(websocket.headers.get("host"), port)
            and check_origin(websocket.headers.get("origin"), port)
        ):
            await websocket.close(code=WS_CLOSE_FORBIDDEN)
            return
        await websocket.accept()
        if not await _authenticate(websocket, token):
            await websocket.close(code=WS_CLOSE_UNAUTHORIZED)
            return
        await websocket.send_json({"type": "auth.ok"})
        await _pump_samples(websocket, hub)


async def _authenticate(websocket: WebSocket, token: str) -> bool:
    # المتصفح لا يسمح بترويسات مخصصة في WebSocket، لذلك الرمز في أول رسالة
    try:
        message = await asyncio.wait_for(websocket.receive_json(), WS_AUTH_TIMEOUT_S)
    except (TimeoutError, WebSocketDisconnect, ValueError):
        return False
    return (
        isinstance(message, dict)
        and message.get("type") == "auth"
        and token_matches(token, message.get("token"))
    )


async def _pump_samples(websocket: WebSocket, hub: TelemetryHub) -> None:
    queue = hub.subscribe()
    try:
        latest = hub.latest()
        if latest is not None:
            await websocket.send_json({"type": "telemetry.sample", "data": sample_to_dict(latest)})
        while True:
            sample = await queue.get()
            await websocket.send_json({"type": "telemetry.sample", "data": sample_to_dict(sample)})
    except WebSocketDisconnect:
        pass
    finally:
        hub.unsubscribe(queue)


def _json(payload: object) -> Response:
    return JSONResponse(payload)
