"""بث محادثة وهمي: كلمات بفواصل قصيرة وتوقيت خادم بصيغة llama.cpp، بلا نموذج حقيقي."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from llmperf.domain.chat import StreamPart

_REPLY = "مرحبًا! هذا رد تجريبي من الوضع الوهمي لقياس سرعة البث في الأداة."


async def fake_stream(base_url: str, payload: dict[str, object]) -> AsyncIterator[StreamPart]:
    for word in _REPLY.split(" "):
        await asyncio.sleep(0.01)
        yield StreamPart(word + " ")
    yield StreamPart(
        timings={"predicted_per_second": 44.6, "prompt_per_second": 820.0, "predicted_n": 12}
    )
