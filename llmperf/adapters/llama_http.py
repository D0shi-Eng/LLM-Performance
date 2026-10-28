"""عميل قراءة فقط لـllama-server: كل الطلبات GET وبمهلة قصيرة.

أي فشل في الشبكة أو نقطة غير مفعّلة يُترجم إلى None بدل رفع استثناء،
لأن المراقبة يجب ألا تنهار حين يكون الخادم متوقفًا أو ناقص الإعداد.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from llmperf.domain.telemetry import ServerStatus, SlotInfo

_log = logging.getLogger(__name__)
_TIMEOUT_S = 1.0
_METRIC_PREFIX = "llamacpp:"


def parse_prometheus(text: str) -> dict[str, float]:
    """يستخرج المقاييس البسيطة؛ يتجاهل التعليقات والسلاسل ذات الوسوم."""
    metrics: dict[str, float] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        name, _, value = line.rpartition(" ")
        if "{" in name:
            continue
        try:
            metrics[name.removeprefix(_METRIC_PREFIX)] = float(value)
        except ValueError:
            _log.debug("Skipping malformed metric line: %r", line)
    return metrics


class LlamaHttp:
    def __init__(self, base_url: str, client: httpx.AsyncClient) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = client

    async def health(self) -> ServerStatus:
        try:
            response = await self._get("/health")
        except (httpx.ConnectError, httpx.TimeoutException):
            return ServerStatus.DOWN
        except httpx.HTTPError:
            return ServerStatus.ERROR
        if response.status_code == 200:
            return ServerStatus.READY
        if response.status_code == 503:
            return ServerStatus.LOADING
        return ServerStatus.ERROR

    async def slots(self) -> list[SlotInfo] | None:
        payload = await self._get_json("/slots")
        if not isinstance(payload, list):
            return None
        try:
            return [_to_slot(item) for item in payload if isinstance(item, dict)]
        except (AttributeError, TypeError, ValueError) as exc:
            # شكل غير متوقع من نسخة أخرى من الخادم: "غير متاح" أصدق من رقم خاطئ
            _log.warning("Unrecognized /slots payload: %s", exc)
            return None

    async def metrics(self) -> dict[str, float] | None:
        response = await self._get_ok("/metrics")
        return parse_prometheus(response.text) if response is not None else None

    async def props(self) -> dict[str, Any] | None:
        payload = await self._get_json("/props")
        return payload if isinstance(payload, dict) else None

    async def _get(self, path: str) -> httpx.Response:
        return await self._client.get(f"{self._base_url}{path}", timeout=_TIMEOUT_S)

    async def _get_ok(self, path: str) -> httpx.Response | None:
        try:
            response = await self._get(path)
        except httpx.HTTPError:
            return None
        return response if response.status_code == 200 else None

    async def _get_json(self, path: str) -> Any:
        response = await self._get_ok(path)
        if response is None:
            return None
        try:
            return response.json()
        except ValueError:
            return None


def _to_slot(item: dict[str, Any]) -> SlotInfo:
    next_token = item.get("next_token") or {}
    # بعض نسخ llama.cpp (مثل b10683) ترجعه قائمة بعنصر واحد بدل كائن
    if isinstance(next_token, list):
        next_token = next_token[0] if next_token else {}
    return SlotInfo(
        id=int(item.get("id", 0)),
        id_task=int(item.get("id_task", -1)),
        n_ctx=int(item.get("n_ctx", 0)),
        is_processing=bool(item.get("is_processing", False)),
        n_decoded=int(next_token.get("n_decoded", 0)),
    )
