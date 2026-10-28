"""الحارس الحراري: يطبّق السياسة على كل عيّنة وينفّذ الإجراء المناسب.

STOP يلغي أي قياس جارٍ ثم يوقف الخادم المملوك فقط؛ الخادم الخارجي ليس ملكنا
فنكتفي بالتنبيه. فقدان المستشعر لا يوقف الخادم (لا دليل على حرارة) لكنه يُنبّه.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol

from llmperf.domain.telemetry import TelemetrySample
from llmperf.domain.thermal import ThermalEvent, ThermalPolicy

_log = logging.getLogger(__name__)

Thresholds = tuple[int, int]


class Notifier(Protocol):
    def notify(self, key: str, **params: object) -> None: ...


class OwnedServer(Protocol):
    def owned_pid(self) -> int | None: ...

    async def stop(self) -> object: ...


@dataclass(frozen=True)
class ThermalAlert:
    event: ThermalEvent
    temp_c: int | None


class ThermalGuard:
    def __init__(
        self,
        thresholds: Callable[[], Thresholds],
        server: OwnedServer,
        notifier: Notifier,
        cancel_jobs: Callable[[], Awaitable[None]],
    ) -> None:
        self._thresholds = thresholds
        self._server = server
        self._notifier = notifier
        self._cancel_jobs = cancel_jobs
        self._policy = ThermalPolicy(*thresholds())
        self._subscribers: set[asyncio.Queue[ThermalAlert]] = set()

    async def on_sample(self, sample: TelemetrySample) -> ThermalEvent:
        self._refresh_policy()
        temp = sample.gpu.temp_c if sample.gpu else None
        event = self._policy.observe(temp)
        if event is ThermalEvent.NONE:
            return event
        if event is ThermalEvent.STOP:
            await self._cancel_jobs()
            if self._server.owned_pid() is not None:
                await self._server.stop()
        _log.warning("Thermal event %s at %s C", event, temp)
        params = {"temp_c": temp} if temp is not None else {}
        self._notifier.notify(f"thermal.{event}", **params)
        self._publish(ThermalAlert(event, temp))
        return event

    async def run(self, samples: asyncio.Queue[TelemetrySample]) -> None:
        while True:
            sample = await samples.get()
            try:
                await self.on_sample(sample)
            except Exception:
                # الحماية الحرارية لا تتوقف أبدًا بسبب عيّنة فشل التعامل معها
                _log.exception("Thermal guard failed to handle a sample")

    def allows_start(self) -> bool:
        """لا تشغيل جديد حتى تعود الحرارة تحت عتبة التحذير لخمس عيّنات."""
        return self._policy.normal

    def subscribe(self) -> asyncio.Queue[ThermalAlert]:
        queue: asyncio.Queue[ThermalAlert] = asyncio.Queue(maxsize=20)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[ThermalAlert]) -> None:
        self._subscribers.discard(queue)

    def _refresh_policy(self) -> None:
        warn_c, stop_c = self._thresholds()
        if (warn_c, stop_c) != (self._policy.warn_c, self._policy.stop_c):
            # عتبات جديدة من الإعدادات تبدأ عدًّا جديدًا
            self._policy = ThermalPolicy(warn_c, stop_c)

    def _publish(self, alert: ThermalAlert) -> None:
        for queue in self._subscribers:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(alert)
