"""مسارات الضبط التلقائي: تشغيل، حالة، إلغاء، وتطبيق مرشح كنسخة جديدة."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import asdict

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from llmperf.adapters.profile_store import ProfileError
from llmperf.api.context import ApiContext
from llmperf.api.errors import error
from llmperf.api.serializers import profile_to_dict
from llmperf.domain.profile import ModelProfile
from llmperf.services.tuner import TuneRefused

_log = logging.getLogger(__name__)
MAX_TRIALS = 5


def register(app: FastAPI, ctx: ApiContext) -> None:
    background: set[asyncio.Task[object]] = set()

    @app.post("/api/tune/run")
    async def run(request: Request) -> Response:
        body = await request.json()
        if not isinstance(body, dict):
            return error("tune.invalid_request", 422)
        trials = body.get("max_trials", MAX_TRIALS)
        if not isinstance(trials, int) or not 1 <= trials <= MAX_TRIALS:
            return error("tune.invalid_request", 422, max_trials=MAX_TRIALS)
        try:
            base = ctx.profiles.get(str(body.get("id")), body.get("version"))
            ctx.tuner.preflight(base)
        except (ProfileError, ValueError):
            return error("profile.not_found", 404, id=body.get("id"))
        except TuneRefused as refused:
            return error(refused.code, 409, **refused.params)
        task = asyncio.create_task(_run(ctx, base, trials))
        background.add(task)
        task.add_done_callback(background.discard)
        return JSONResponse({"running": True}, status_code=202)

    @app.get("/api/tune/status")
    async def status() -> Response:
        report = ctx.tuner.report()
        return JSONResponse(asdict(report) if report else None)

    @app.post("/api/tune/cancel")
    async def cancel() -> Response:
        ctx.tuner.cancel()
        return JSONResponse({"running": ctx.tuner.running})

    @app.post("/api/tune/apply")
    async def apply(request: Request) -> Response:
        body = await request.json()
        name = body.get("name") if isinstance(body, dict) else None
        try:
            saved = ctx.tuner.apply(str(name))
        except TuneRefused as refused:
            return error(refused.code, 409, **refused.params)
        except ProfileError as exc:
            return error(exc.code, 422, **exc.params)
        return JSONResponse(profile_to_dict(saved))


async def _run(ctx: ApiContext, base: ModelProfile, trials: int) -> object:
    try:
        return await ctx.tuner.run(base, max_trials=trials)
    except TuneRefused as refused:
        _log.warning("Tuning refused after preflight: %s", refused.code)
        return None
