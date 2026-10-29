"""خدمة المحادثة: تبث رد الخادم المراقَب الآن حدثًا حدثًا، وتنهي بإحصاءات السرعة.

التحقق من الرسائل يحدث قبل بدء البث ليُرفض الطلب برمز واضح، والأخطاء أثناء البث
تصل كحدث أخير بدل قطع الاتصال بصمت.
"""

from __future__ import annotations

import time
from collections.abc import AsyncIterator, Callable
from dataclasses import asdict
from typing import Any

from llmperf.domain.chat import (
    ChatError,
    ChatMessage,
    StreamPart,
    as_payload,
    clamp_options,
    measure,
    parse_messages,
)

StreamFn = Callable[[str, dict[str, object]], AsyncIterator[StreamPart]]


class ChatService:
    def __init__(
        self,
        stream: StreamFn,
        target_url: Callable[[], str],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._stream = stream
        self._target_url = target_url
        self._clock = clock

    def prepare(self, body: dict[str, Any]) -> dict[str, object]:
        """يتحقق من الطلب ويبني حمولة الخادم؛ يرفع ChatError قبل أي بث."""
        messages: list[ChatMessage] = parse_messages(body.get("messages"))
        temperature, max_tokens = clamp_options(body.get("temperature"), body.get("max_tokens"))
        return {
            "messages": as_payload(messages),
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

    async def run(self, payload: dict[str, object]) -> AsyncIterator[dict[str, object]]:
        started = self._clock()
        first: float | None = None
        tokens = 0
        timings: dict[str, object] | None = None
        try:
            async for part in self._stream(self._target_url(), payload):
                if part.text:
                    first = first if first is not None else self._clock()
                    tokens += 1
                    yield {"type": "delta", "text": part.text}
                timings = part.timings or timings
        except ChatError as exc:
            yield {"type": "error", "code": exc.code, "params": exc.params}
            return
        stats = measure(started, first, self._clock(), tokens, timings)
        yield {"type": "done", **asdict(stats)}
