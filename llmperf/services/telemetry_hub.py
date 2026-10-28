"""جامع القياس الحي: عيّنة كل ثانية، ذاكرة دائرية، وبث غير حاجب للمشتركين."""

from __future__ import annotations

import asyncio
import csv
import logging
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import replace
from typing import TextIO

from llmperf.domain.ports import GpuSource, HostSource, ServerProbe
from llmperf.domain.telemetry import (
    GpuReading,
    HostReading,
    ServerReading,
    ServerStatus,
    TelemetrySample,
    primary_bottleneck,
)

_log = logging.getLogger(__name__)
_QUEUE_SIZE = 10

CSV_COLUMNS = (
    "t",
    "gpu_util_pct",
    "vram_used_mb",
    "gpu_temp_c",
    "power_w",
    "bottleneck",
    "cpu_pct",
    "ram_used_mb",
    "swap_used_mb",
    "server_status",
    "gen_tok_s",
)


class TelemetryHub:
    def __init__(
        self,
        gpu: GpuSource,
        host: HostSource,
        server: ServerProbe,
        now: Callable[[], float],
        capacity: int = 900,
    ) -> None:
        self._gpu = gpu
        self._host = host
        self._server = server
        self._now = now
        self._samples: deque[TelemetrySample] = deque(maxlen=capacity)
        self._subscribers: set[asyncio.Queue[TelemetrySample]] = set()
        self._last_host: HostReading | None = None
        self._last_server: ServerReading | None = None

    async def tick(self) -> TelemetrySample:
        """يأخذ عيّنة واحدة؛ فشل مصدر لا يُسقط العيّنة ما دامت له قراءة سابقة."""
        sample = TelemetrySample(
            t=self._now(),
            gpu=self._read_gpu(),
            host=self._read_host(),
            server=await self._read_server(),
        )
        self._samples.append(sample)
        self._publish(sample)
        return sample

    async def run(
        self,
        interval_s: float = 1.0,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        while True:
            try:
                await self.tick()
            except Exception:
                # لا نوقف المراقبة بسبب عيّنة فاشلة؛ نسجّل ونكمل
                _log.exception("Telemetry tick failed")
            await sleep(interval_s)

    def latest(self) -> TelemetrySample | None:
        return self._samples[-1] if self._samples else None

    def history(self, seconds: float) -> list[TelemetrySample]:
        latest = self.latest()
        if latest is None:
            return []
        start = latest.t - seconds
        return [s for s in self._samples if s.t >= start]

    def subscribe(self) -> asyncio.Queue[TelemetrySample]:
        queue: asyncio.Queue[TelemetrySample] = asyncio.Queue(maxsize=_QUEUE_SIZE)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[TelemetrySample]) -> None:
        self._subscribers.discard(queue)

    def export_csv(self, fp: TextIO) -> int:
        writer = csv.writer(fp, lineterminator="\n")
        writer.writerow(CSV_COLUMNS)
        for sample in self._samples:
            writer.writerow(_csv_row(sample))
        return len(self._samples)

    def _read_gpu(self) -> GpuReading | None:
        try:
            return self._gpu.read()
        except Exception:
            _log.exception("GPU source failed")
            return None

    def _read_host(self) -> HostReading:
        try:
            self._last_host = self._host.read()
        except Exception:
            if self._last_host is None:
                raise
            _log.exception("Host source failed; reusing previous reading")
        return self._last_host

    async def _read_server(self) -> ServerReading:
        try:
            self._last_server = await self._server.read()
        except Exception:
            if self._last_server is None:
                raise
            # لا نعرض بيانات قديمة على أنها حية: الحالة "خطأ" والقيم الحية فارغة
            _log.exception("Server probe failed")
            return replace(
                self._last_server,
                status=ServerStatus.ERROR,
                gen_tok_s=None,
                slots_busy=None,
                prompt_tok_s_avg=None,
            )
        return self._last_server

    def _publish(self, sample: TelemetrySample) -> None:
        for queue in self._subscribers:
            if queue.full():
                # المشترك البطيء يفقد الأقدم ولا يُبطئ الجامع
                queue.get_nowait()
            queue.put_nowait(sample)


def _csv_row(sample: TelemetrySample) -> tuple[object, ...]:
    gpu = sample.gpu
    bottleneck = primary_bottleneck(gpu.throttle) if gpu else None
    return (
        sample.t,
        gpu.util_pct if gpu else "",
        gpu.vram_used_mb if gpu else "",
        gpu.temp_c if gpu else "",
        gpu.power_w if gpu else "",
        bottleneck or "",
        sample.host.cpu_pct,
        sample.host.ram_used_mb,
        sample.host.swap_used_mb,
        sample.server.status,
        "" if sample.server.gen_tok_s is None else round(sample.server.gen_tok_s, 2),
    )
