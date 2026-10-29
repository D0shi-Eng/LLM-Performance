"""مسارات وضع الألعاب: قائمة الألعاب وإخلاء الكرت، والتقاط الإطارات ونتائج الجلسات."""

from __future__ import annotations

import asyncio
from dataclasses import asdict
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from llmperf.adapters.settings_store import Settings
from llmperf.api.context import ApiContext
from llmperf.api.errors import error
from llmperf.domain.tweaks import TweakError

_REQUEST_ERRORS = {"tweak.invalid_target", "capture.invalid_duration"}


def register(app: FastAPI, ctx: ApiContext) -> None:
    @app.get("/api/games")
    async def games() -> Response:
        return JSONResponse(_state(ctx))

    @app.put("/api/games")
    async def update_games(request: Request) -> Response:
        body = await _body(request)
        current = ctx.settings.load()
        changes: dict[str, Any] = {}
        if "games" in body:
            changes["games"] = body["games"]
        if "free_vram" in body:
            changes["free_vram_for_games"] = body["free_vram"]
        if "boost" in body:
            changes["boost_games"] = body["boost"]
        try:
            updated = Settings.from_mapping({**asdict(current), **changes})
        except (ValueError, TypeError):
            return error("settings.invalid", 422)
        ctx.settings.save(updated)
        return JSONResponse(_state(ctx))

    @app.get("/api/games/candidates")
    async def candidates() -> Response:
        return JSONResponse(await asyncio.to_thread(ctx.games.candidates))

    @app.get("/api/games/sessions/{name}")
    async def session_detail(name: str) -> Response:
        try:
            detail = await asyncio.to_thread(ctx.captures.detail, name)
        except TweakError as exc:
            return error(exc.code, 404)
        return JSONResponse(asdict(detail))

    @app.get("/api/games/sessions")
    async def sessions() -> Response:
        items = await asyncio.to_thread(ctx.captures.sessions)
        return JSONResponse([asdict(item) for item in items])

    @app.post("/api/games/capture")
    async def capture(request: Request) -> Response:
        body = await _body(request)
        process, seconds = body.get("process"), body.get("seconds")
        if (
            not isinstance(process, str)
            or not isinstance(seconds, int)
            or isinstance(seconds, bool)
        ):
            return error("request.invalid_body", 422)
        try:
            name = await asyncio.to_thread(ctx.captures.start, process, seconds)
        except TweakError as exc:
            status = 422 if exc.code in _REQUEST_ERRORS else 409
            return error(exc.code, status, **exc.params)
        return JSONResponse({"file": name})


def _state(ctx: ApiContext) -> dict[str, Any]:
    settings = ctx.settings.load()
    status = ctx.games.status()
    return {
        "games": list(settings.games),
        "free_vram": settings.free_vram_for_games,
        "boost": settings.boost_games,
        "running": status.game,
        "freed_profile": status.freed_profile,
        "boosted": status.boosted,
        "presentmon": ctx.captures.tool_present(),
    }


async def _body(request: Request) -> dict[str, Any]:
    try:
        body = await request.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}
