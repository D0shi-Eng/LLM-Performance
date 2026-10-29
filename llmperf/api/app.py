"""تجميع تطبيق FastAPI: الوسيط الأمني، مجموعات المسارات، والمهام الخلفية."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from llmperf.api import (
    routes_advisor,
    routes_bench,
    routes_chat,
    routes_discovery,
    routes_games,
    routes_library,
    routes_presets,
    routes_profiles,
    routes_servers,
    routes_settings,
    routes_telemetry,
    routes_tune,
    routes_tweaks,
    ws,
)
from llmperf.api.context import ApiContext
from llmperf.api.guard import install_guard


def create_app(
    ctx: ApiContext,
    token: str,
    port: int,
    static_dir: Path | None,
    run_background: bool = True,
    on_shutdown: Sequence[Callable[[], Awaitable[None]]] = (),
) -> FastAPI:
    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        tasks: list[asyncio.Task[None]] = []
        if run_background:
            tasks.append(asyncio.create_task(ctx.hub.run()))
            tasks.append(asyncio.create_task(ctx.thermal.run(ctx.hub.subscribe())))
            tasks.append(asyncio.create_task(ctx.helper.keep_alive()))
            tasks.append(asyncio.create_task(ctx.games.run()))
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            for task in tasks:
                with contextlib.suppress(asyncio.CancelledError):
                    await task
            # إغلاق الأداة يوقف الخادم الذي شغّلته؛ Job Object يضمن ذلك حتى عند التعطل
            await ctx.supervisor.stop()
            # موارد يملكها جذر التركيب (عميل HTTP المشترك) تُغلق بعد توقف كل من يستخدمها
            for close in on_shutdown:
                await close()

    app = FastAPI(
        title="LLM Performance Studio",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    install_guard(app, token, port)
    routes_telemetry.register(app, ctx)
    routes_settings.register(app, ctx)
    routes_profiles.register(app, ctx)
    routes_servers.register(app, ctx)
    routes_bench.register(app, ctx)
    routes_tune.register(app, ctx)
    routes_discovery.register(app, ctx)
    routes_advisor.register(app, ctx)
    routes_tweaks.register(app, ctx)
    routes_games.register(app, ctx)
    routes_presets.register(app, ctx)
    routes_chat.register(app, ctx)
    routes_library.register(app, ctx)
    ws.register(app, ctx, token, port)
    if static_dir is not None and static_dir.is_dir():
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="ui")
    return app
