"""مسارات التحكم بالخادم: البوابات تُفحص فورًا، والتحميل يكمل في الخلفية."""

from __future__ import annotations

import asyncio
import logging

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from llmperf.adapters.profile_store import ProfileError
from llmperf.api.context import ApiContext
from llmperf.api.errors import error
from llmperf.api.serializers import snapshot_to_dict
from llmperf.domain.profile import ModelProfile
from llmperf.services.server_supervisor import StartRefused

_log = logging.getLogger(__name__)
MAX_LOG_LINES = 2000


def register(app: FastAPI, ctx: ApiContext) -> None:
    # نحتفظ بمرجع المهام حتى لا يجمعها جامع القمامة أثناء التحميل
    background: set[asyncio.Task[object]] = set()

    @app.get("/api/servers/state")
    async def state() -> Response:
        return JSONResponse(snapshot_to_dict(ctx.supervisor.snapshot()))

    @app.post("/api/servers/start")
    async def start(request: Request) -> Response:
        body = await request.json()
        profile_id = body.get("id") if isinstance(body, dict) else None
        version = body.get("version") if isinstance(body, dict) else None
        try:
            profile = ctx.profiles.get(str(profile_id), version)
            ctx.supervisor.preflight(profile)
        except (ProfileError, ValueError):
            return error("profile.not_found", 404, id=profile_id)
        except StartRefused as refused:
            return error(refused.code, 409, **refused.params)
        task = asyncio.create_task(_start(ctx, profile))
        background.add(task)
        task.add_done_callback(background.discard)
        return JSONResponse(snapshot_to_dict(ctx.supervisor.snapshot()), status_code=202)

    @app.post("/api/servers/stop")
    async def stop() -> Response:
        return JSONResponse(snapshot_to_dict(await ctx.supervisor.stop()))

    @app.get("/api/logs")
    async def logs(lines: int = 200, source: str = "server") -> Response:
        if not 1 <= lines <= MAX_LOG_LINES:
            return error("request.invalid_lines", 422, min=1, max=MAX_LOG_LINES)
        if source not in ("server", "app"):
            return error("request.invalid_source", 422)
        buffer = ctx.logs if source == "server" else ctx.activity
        return JSONResponse({"lines": buffer.tail(lines)})


async def _start(ctx: ApiContext, profile: ModelProfile) -> object:
    try:
        return await ctx.supervisor.start(profile)
    except StartRefused as refused:
        # تغيّر شيء بين الفحص والتشغيل؛ الحالة تبقى كما هي وتصل الواجهة عبر السجل
        _log.warning("Start refused after preflight: %s %s", refused.code, refused.params)
        return None
