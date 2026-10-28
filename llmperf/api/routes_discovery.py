"""مسارات الاستكشاف: فحص المنافذ المحلية، واختيار الخادم الخارجي المراقَب."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from llmperf.adapters.discovery import DiscoveredServer
from llmperf.api.context import ApiContext
from llmperf.api.errors import error


def register(app: FastAPI, ctx: ApiContext) -> None:
    @app.get("/api/discovery")
    async def last() -> Response:
        return JSONResponse(_body(ctx, ctx.discovery.last()))

    @app.post("/api/discovery/scan")
    async def scan() -> Response:
        return JSONResponse(_body(ctx, await ctx.discovery.scan()))

    @app.post("/api/discovery/watch")
    async def watch(request: Request) -> Response:
        body = await request.json()
        url = body.get("url") if isinstance(body, dict) else None
        # نقبل فقط عنوانًا ظهر في آخر فحص ومن نوع تستطيع الأداة مراقبته
        allowed = {s.url for s in ctx.discovery.last() if s.monitorable}
        if url not in allowed:
            return error("discovery.not_monitorable", 422, url=url)
        ctx.probe.set_default(str(url))
        return JSONResponse(_body(ctx, ctx.discovery.last()))


def _body(ctx: ApiContext, servers: list[DiscoveredServer]) -> dict[str, Any]:
    return {
        "servers": [{**asdict(s), "monitorable": s.monitorable} for s in servers],
        "watched": ctx.probe.default_url,
    }
