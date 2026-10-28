"""مسارات المستشار: التوصيات الحالية، وتنفيذ إصلاح آمن بطلب صريح من المستخدم."""

from __future__ import annotations

import asyncio
from dataclasses import asdict

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from llmperf.api.context import ApiContext
from llmperf.api.errors import error


def register(app: FastAPI, ctx: ApiContext) -> None:
    @app.get("/api/advisor")
    async def advice() -> Response:
        items = await asyncio.to_thread(ctx.advisor.advice)
        return JSONResponse([asdict(item) for item in items])

    @app.post("/api/advisor/apply")
    async def apply(request: Request) -> Response:
        body = await request.json()
        action = body.get("action") if isinstance(body, dict) else None
        try:
            applied = await asyncio.to_thread(ctx.advisor.apply, str(action))
        except ValueError:
            return error("advisor.unknown_action", 422, action=action)
        if not applied:
            return error("advisor.apply_failed", 409, action=action)
        items = await asyncio.to_thread(ctx.advisor.advice)
        return JSONResponse([asdict(item) for item in items])
