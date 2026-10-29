"""بث الرد من خادم متوافق مع OpenAI (llama.cpp وغيره): أجزاء نصية ثم توقيت الخادم إن وُجد."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator

import httpx

from llmperf.domain.chat import ChatError, StreamPart


async def stream_chat(
    client: httpx.AsyncClient, base_url: str, payload: dict[str, object]
) -> AsyncIterator[StreamPart]:
    try:
        async with client.stream(
            "POST",
            f"{base_url}/v1/chat/completions",
            json={**payload, "stream": True},
            timeout=None,
        ) as response:
            if response.status_code != 200:
                raise ChatError("chat.server_error", status=response.status_code)
            async for line in response.aiter_lines():
                part = _parse(line)
                if part is not None:
                    yield part
    except httpx.HTTPError as exc:
        raise ChatError("chat.server_unreachable", reason=type(exc).__name__) from exc


def _parse(line: str) -> StreamPart | None:
    if not line.startswith("data:"):
        return None
    data = line[5:].strip()
    if not data or data == "[DONE]":
        return None
    try:
        chunk = json.loads(data)
    except json.JSONDecodeError:
        return None
    choices = chunk.get("choices") or [{}]
    delta = choices[0].get("delta") or {}
    text = delta.get("content") or ""
    timings = chunk.get("timings") if isinstance(chunk.get("timings"), dict) else None
    return StreamPart(text, timings) if text or timings else None
