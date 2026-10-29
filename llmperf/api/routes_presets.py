"""مسارات الأنماط: معاينة، تطبيق كدفعة، والتراجع عن الدفعة."""

from __future__ import annotations

import asyncio
from dataclasses import asdict

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from llmperf.api.context import ApiContext
from llmperf.api.errors import error
from llmperf.domain.presets import PRESETS
from llmperf.domain.tweaks import TweakError


def register(app: FastAPI, ctx: ApiContext) -> None:
    @app.get("/api/presets")
    async def presets() -> Response:
        def build() -> list[dict[str, object]]:
            return [
                {"id": preset, "items": [asdict(p) for p in ctx.presets.preview(preset)]}
                for preset in PRESETS
            ]

        return JSONResponse(await asyncio.to_thread(build))

    @app.post("/api/presets/apply")
    async def apply(request: Request) -> Response:
        body = await request.json()
        preset = body.get("id") if isinstance(body, dict) else None
        if not isinstance(preset, str):
            return error("request.invalid_body", 422)
        try:
            result = await asyncio.to_thread(ctx.presets.apply, preset)
        except TweakError as exc:
            return error(exc.code, 422, **exc.params)
        return JSONResponse({**asdict(result), "applied": result.applied})

    @app.post("/api/presets/revert")
    async def revert(request: Request) -> Response:
        body = await request.json()
        batch = body.get("batch") if isinstance(body, dict) else None
        if not isinstance(batch, str):
            return error("request.invalid_body", 422)
        try:
            reverted, skipped = await asyncio.to_thread(ctx.presets.revert, batch)
        except TweakError as exc:
            return error(exc.code, 409, **exc.params)
        return JSONResponse({"reverted": reverted, "skipped": skipped})
