"""مسارات القياس: آخر عيّنة، السجل، وتصدير CSV."""

from __future__ import annotations

import io

from fastapi import FastAPI, Response
from fastapi.responses import JSONResponse

from llmperf.api.context import ApiContext
from llmperf.api.errors import error
from llmperf.domain.telemetry import sample_to_dict

MAX_HISTORY_S = 900


def register(app: FastAPI, ctx: ApiContext) -> None:
    @app.get("/api/telemetry/latest")
    async def latest() -> Response:
        sample = ctx.hub.latest()
        if sample is None:
            return Response(status_code=204)
        return JSONResponse(sample_to_dict(sample))

    @app.get("/api/telemetry/history")
    async def history(seconds: int = 300) -> Response:
        if not 1 <= seconds <= MAX_HISTORY_S:
            return error("request.invalid_seconds", 422, min=1, max=MAX_HISTORY_S)
        return JSONResponse([sample_to_dict(s) for s in ctx.hub.history(seconds)])

    @app.get("/api/telemetry/export.csv")
    async def export_csv() -> Response:
        buffer = io.StringIO()
        ctx.hub.export_csv(buffer)
        return Response(
            buffer.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="llmperf-session.csv"'},
        )
