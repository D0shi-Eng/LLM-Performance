"""مسبار خادم llama: يجمع health و props و slots و metrics في قراءة واحدة."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from llmperf.adapters.llama_http import LlamaHttp
from llmperf.domain.rate import GenerationRateTracker
from llmperf.domain.telemetry import Ownership, ServerReading, ServerStatus, SlotInfo


@dataclass(frozen=True)
class _Identity:
    build: str | None
    model_alias: str | None


class LlamaServerProbe:
    """مصدر ServerProbe؛ يخزّن هوية الخادم (props) حتى يخرج من حالة READY."""

    def __init__(
        self,
        http: LlamaHttp,
        base_url: str,
        ownership: Ownership,
        tracker: GenerationRateTracker,
        now: Callable[[], float],
    ) -> None:
        self._http = http
        self._base_url = base_url
        self._ownership = ownership
        self._tracker = tracker
        self._now = now
        self._identity: _Identity | None = None

    async def read(self) -> ServerReading:
        status = await self._http.health()
        if status is not ServerStatus.READY:
            # الخادم أُعيد تشغيله أو توقف: الهوية القديمة لم تعد موثوقة
            self._identity = None
            return self._empty(status)

        identity = await self._load_identity()
        slots = await self._http.slots()
        metrics = await self._http.metrics()
        counter = metrics.get("tokens_predicted_total") if metrics else None
        return ServerReading(
            status=status,
            ownership=self._ownership,
            base_url=self._base_url,
            build=identity.build,
            model_alias=identity.model_alias,
            n_ctx=slots[0].n_ctx if slots else None,
            slots_busy=_busy(slots),
            gen_tok_s=self._tracker.update(self._now(), slots, counter),
            last_gen_tok_s=self._tracker.last_request_rate(),
            prompt_tok_s_avg=metrics.get("prompt_tokens_seconds") if metrics else None,
            n_tokens_max=_as_int(metrics.get("n_tokens_max")) if metrics else None,
            metrics_enabled=metrics is not None,
        )

    async def _load_identity(self) -> _Identity:
        if self._identity is None:
            props = await self._http.props() or {}
            self._identity = _Identity(
                build=_as_str(props.get("build_info")),
                model_alias=_as_str(props.get("model_alias")),
            )
        return self._identity

    def _empty(self, status: ServerStatus) -> ServerReading:
        return ServerReading(
            status=status,
            ownership=self._ownership,
            base_url=self._base_url,
            build=None,
            model_alias=None,
            n_ctx=None,
            slots_busy=None,
            gen_tok_s=None,
            prompt_tok_s_avg=None,
            n_tokens_max=None,
            metrics_enabled=False,
        )


def _busy(slots: list[SlotInfo] | None) -> int | None:
    return None if slots is None else sum(1 for s in slots if s.is_processing)


def _as_str(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _as_int(value: float | None) -> int | None:
    return None if value is None else int(value)
