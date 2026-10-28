"""مسارات الإعدادات: التحديث جزئي ويُدمج مع القيم الحالية."""

from __future__ import annotations

from dataclasses import asdict

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from llmperf.adapters.settings_store import Settings
from llmperf.api.context import ApiContext
from llmperf.api.errors import error


def register(app: FastAPI, ctx: ApiContext) -> None:
    @app.get("/api/settings")
    async def read_settings() -> Response:
        return JSONResponse(asdict(ctx.settings.load()))

    @app.put("/api/settings")
    async def write_settings(request: Request) -> Response:
        try:
            body = await request.json()
            if not isinstance(body, dict):
                raise ValueError("body must be an object")
            # تغيير اللغة وحدها يجب ألا يعيد عتبات الحرارة للافتراضي
            settings = Settings.from_mapping({**asdict(ctx.settings.load()), **body})
        except (ValueError, TypeError):
            return error("settings.invalid", 422)
        ctx.settings.save(settings)
        return JSONResponse(asdict(settings))
