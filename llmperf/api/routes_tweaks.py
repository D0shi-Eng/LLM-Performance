"""مسارات مركز التحكم: الإعدادات، التطبيق، التراجع، السجل، نقطة الاستعادة، والمساعد."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from llmperf.api.context import ApiContext
from llmperf.api.errors import error
from llmperf.domain.tweaks import TweakError

# أخطاء في الطلب نفسه (422)؛ ما عداها تعارض مع حالة الجهاز (409)
_REQUEST_ERRORS = {
    "tweak.unknown",
    "tweak.invalid_value",
    "tweak.invalid_target",
    "tweak.out_of_range",
    "request.invalid_body",
}


def register(app: FastAPI, ctx: ApiContext) -> None:
    @app.get("/api/tweaks")
    async def tweaks() -> Response:
        items = await asyncio.to_thread(ctx.tweaks.list)
        return JSONResponse([asdict(item) for item in items])

    @app.get("/api/tweaks/history")
    async def history() -> Response:
        changes = await asyncio.to_thread(ctx.tweaks.history)
        return JSONResponse([asdict(change) for change in reversed(changes)])

    @app.post("/api/tweaks/apply")
    async def apply(request: Request) -> Response:
        body = await _body(request)
        tweak, target = body.get("tweak"), body.get("target", "")
        if not isinstance(tweak, str) or not isinstance(target, str) or "value" not in body:
            return error("request.invalid_body", 422)
        return await _run(lambda: asdict(ctx.tweaks.apply(tweak, target, body["value"])))

    @app.post("/api/tweaks/revert")
    async def revert(request: Request) -> Response:
        change_id = (await _body(request)).get("id")
        if not isinstance(change_id, int) or isinstance(change_id, bool):
            return error("request.invalid_body", 422)
        return await _run(lambda: asdict(ctx.tweaks.revert(change_id)))

    @app.post("/api/tweaks/revert-all")
    async def revert_all() -> Response:
        return await _run(lambda: {"reverted": ctx.tweaks.revert_all()})

    @app.post("/api/tweaks/restore-point")
    async def restore_point() -> Response:
        return await _run(lambda: {"outcome": ctx.tweaks.create_restore_point()})

    @app.get("/api/helper")
    async def helper_status() -> Response:
        # الطلب نفسه يحاول تشغيل المساعد إن كان مثبتًا، فتظهر حالته الفعلية بعد التثبيت مباشرة
        await ctx.helper.ensure_running()
        status = await asyncio.to_thread(ctx.helper.status)
        return JSONResponse(asdict(status))

    @app.post("/api/helper/enable")
    async def helper_enable() -> Response:
        started = await asyncio.to_thread(ctx.helper.request_install)
        return JSONResponse({"started": started})

    @app.post("/api/helper/disable")
    async def helper_disable() -> Response:
        started = await asyncio.to_thread(ctx.helper.request_uninstall)
        return JSONResponse({"started": started})


async def _body(request: Request) -> dict[str, Any]:
    try:
        body = await request.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}


async def _run(action: Callable[[], dict[str, Any]]) -> Response:
    try:
        return JSONResponse(await asyncio.to_thread(action))
    except TweakError as exc:
        status = 422 if exc.code in _REQUEST_ERRORS else 409
        return error(exc.code, status, **exc.params)
