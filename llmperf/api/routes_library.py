"""مسارات مكتبة النماذج: بحث، ملفات بتقدير الملاءمة، وتنزيل واحد مع حالته وإلغائه."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from llmperf.api.context import ApiContext
from llmperf.api.errors import error
from llmperf.domain.library import LibraryError

_CONFLICTS = {"library.busy"}
_UPSTREAM = {"library.hub_unreachable", "library.repo_not_found"}


def register(app: FastAPI, ctx: ApiContext) -> None:
    @app.get("/api/library/search")
    async def search(q: str = "") -> Response:
        return await _run(lambda: [asdict(m) for m in ctx.library.search(q)])

    @app.get("/api/library/files")
    async def files(repo: str = "") -> Response:
        return await _run(lambda: [asdict(f) for f in ctx.library.files(repo)])

    @app.get("/api/library/download")
    async def download_state() -> Response:
        state = ctx.library.state()
        return JSONResponse(asdict(state) if state else None)

    @app.post("/api/library/download")
    async def download(request: Request) -> Response:
        body = await request.json()
        if not isinstance(body, dict):
            return error("request.invalid_body", 422)
        return await _run(lambda: asdict(ctx.library.start(body.get("repo"), body.get("path"))))

    @app.post("/api/library/cancel")
    async def cancel() -> Response:
        ctx.library.cancel()
        return JSONResponse({"cancelled": True})


async def _run(action: Callable[[], Any]) -> Response:
    try:
        return JSONResponse(await asyncio.to_thread(action))
    except LibraryError as exc:
        status = 409 if exc.code in _CONFLICTS else 502 if exc.code in _UPSTREAM else 422
        return error(exc.code, status, **exc.params)
