"""المحادثة المدمجة: التحقق من الرسائل، وأحداث البث، وحساب السرعة من التوقيت."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

ROLES = ("system", "user", "assistant")
MAX_MESSAGES = 60
MAX_CHARS = 32_000
MAX_TOKENS_LIMIT = 8192


class ChatError(Exception):
    def __init__(self, code: str, **params: object) -> None:
        super().__init__(code)
        self.code = code
        self.params = params


@dataclass(frozen=True)
class ChatMessage:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class StreamPart:
    """جزء من الرد المبثوث: نص، أو توقيت الخادم في الجزء الأخير."""

    text: str = ""
    timings: dict[str, object] | None = None


@dataclass(frozen=True)
class ChatStats:
    tokens: int
    tok_s: float | None
    ttft_ms: float | None
    prompt_tok_s: float | None = None


def parse_messages(raw: object) -> list[ChatMessage]:
    """رسائل من الواجهة؛ أي شكل غير متوقع يُرفض كاملًا برمز واحد."""
    if not isinstance(raw, list) or not 0 < len(raw) <= MAX_MESSAGES:
        raise ChatError("chat.invalid_messages", max=MAX_MESSAGES)
    messages: list[ChatMessage] = []
    for item in raw:
        if not isinstance(item, dict) or item.get("role") not in ROLES:
            raise ChatError("chat.invalid_messages", max=MAX_MESSAGES)
        content = item.get("content")
        if not isinstance(content, str) or len(content) > MAX_CHARS:
            raise ChatError("chat.invalid_messages", max=MAX_MESSAGES)
        messages.append(ChatMessage(item["role"], content))
    if messages[-1].role != "user":
        raise ChatError("chat.invalid_messages", max=MAX_MESSAGES)
    return messages


def measure(
    started: float,
    first_token: float | None,
    finished: float,
    tokens: int,
    server: dict[str, object] | None = None,
) -> ChatStats:
    """توقيت الخادم (llama.cpp timings) أدق من القياس من بعيد؛ نستخدمه إن وُجد."""
    ttft = (first_token - started) * 1000 if first_token is not None else None
    if server:
        predicted = server.get("predicted_per_second")
        prompt = server.get("prompt_per_second")
        count = server.get("predicted_n")
        return ChatStats(
            tokens=int(count) if isinstance(count, int | float) else tokens,
            tok_s=float(predicted) if isinstance(predicted, int | float) else None,
            ttft_ms=ttft,
            prompt_tok_s=float(prompt) if isinstance(prompt, int | float) else None,
        )
    generation_s = finished - first_token if first_token is not None else 0
    # أول توكن لا يُحسب ضمن زمن التوليد لأنه يشمل معالجة الطلب
    rate = (tokens - 1) / generation_s if tokens > 1 and generation_s > 0 else None
    return ChatStats(tokens=tokens, tok_s=rate, ttft_ms=ttft)


def clamp_options(temperature: object, max_tokens: object) -> tuple[float, int]:
    temp = float(temperature) if isinstance(temperature, int | float) else 0.7
    limit = (
        int(max_tokens)
        if isinstance(max_tokens, int) and not isinstance(max_tokens, bool)
        else 1024
    )
    return min(max(temp, 0.0), 2.0), min(max(limit, 1), MAX_TOKENS_LIMIT)


def as_payload(messages: Sequence[ChatMessage]) -> list[dict[str, str]]:
    return [{"role": m.role, "content": m.content} for m in messages]
