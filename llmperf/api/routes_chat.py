"""مسار المحادثة: بث NDJSON (سطر JSON لكل حدث) من الخادم المراقَب إلى الواجهة."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator

from fastapi import FastAPI, Request, Response
from fastapi.responses import StreamingResponse

from llmperf.api.context import ApiContext
from llmperf.api.errors import error
from llmperf.domain.chat import ChatError


def register(app: FastAPI, ctx: ApiContext) -> None:
    @app.post("/api/chat")
    async def chat(request: Request) -> Response:
        try:
            body = await request.json()
        except ValueError:
            body = None
        if not isinstance(body, dict):
            return error("request.invalid_body", 422)
        try:
            payload = ctx.chat.prepare(body)
        except ChatError as exc:
            return error(exc.code, 422, **exc.params)

        async def events() -> AsyncIterator[bytes]:
            async for event in ctx.chat.run(payload):
                yield (json.dumps(event, ensure_ascii=False) + "\n").encode()

        return StreamingResponse(events(), media_type="application/x-ndjson")
