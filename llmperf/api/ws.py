"""قناة WebSocket واحدة تجمع كل الأحداث الحية: القياس، حالة الخادم، السجل، والحرارة."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from llmperf.api.context import ApiContext
from llmperf.api.security import check_host, check_origin, token_matches
from llmperf.api.serializers import snapshot_to_dict
from llmperf.domain.telemetry import sample_to_dict

WS_AUTH_TIMEOUT_S = 2.0
WS_CLOSE_UNAUTHORIZED = 4401
WS_CLOSE_FORBIDDEN = 4403

Message = dict[str, Any]


def register(app: FastAPI, ctx: ApiContext, token: str, port: int) -> None:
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
        await _stream_events(websocket, ctx)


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


async def _stream_events(websocket: WebSocket, ctx: ApiContext) -> None:
    outbox: asyncio.Queue[Message] = asyncio.Queue(maxsize=500)
    sources: list[tuple[Any, Callable[[Any], Message]]] = [
        (ctx.hub, lambda s: {"type": "telemetry.sample", "data": sample_to_dict(s)}),
        (ctx.supervisor, lambda s: {"type": "server.state", "data": snapshot_to_dict(s)}),
        (ctx.logs, lambda line: {"type": "server.log", "data": line}),
        (ctx.activity, lambda line: {"type": "app.log", "data": line}),
        (ctx.thermal, lambda a: {"type": "thermal.alert", "data": _alert(a)}),
        (ctx.lab, lambda p: {"type": "bench.progress", "data": asdict(p)}),
        (ctx.tuner, lambda r: {"type": "tune.report", "data": asdict(r)}),
    ]
    subscriptions = [(source, source.subscribe(), encode) for source, encode in sources]
    forwarders = [
        asyncio.create_task(_forward(queue, encode, outbox)) for _, queue, encode in subscriptions
    ]
    try:
        await websocket.send_json(
            {"type": "server.state", "data": snapshot_to_dict(ctx.supervisor.snapshot())}
        )
        latest = ctx.hub.latest()
        if latest is not None:
            await websocket.send_json({"type": "telemetry.sample", "data": sample_to_dict(latest)})
        while True:
            await websocket.send_json(await outbox.get())
    except WebSocketDisconnect:
        pass
    finally:
        for task in forwarders:
            task.cancel()
        for task in forwarders:
            with contextlib.suppress(asyncio.CancelledError):
                await task
        for source, queue, _ in subscriptions:
            source.unsubscribe(queue)


async def _forward(
    queue: asyncio.Queue[Any], encode: Callable[[Any], Message], outbox: asyncio.Queue[Message]
) -> None:
    while True:
        message = encode(await queue.get())
        if outbox.full():
            outbox.get_nowait()
        outbox.put_nowait(message)


def _alert(alert: Any) -> dict[str, Any]:
    data = asdict(alert)
    data["event"] = str(alert.event)
    return data
