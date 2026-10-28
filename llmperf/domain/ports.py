"""منافذ القراءة: العقود التي تنفّذها المحوّلات وتستهلكها الخدمات."""

from __future__ import annotations

from typing import Protocol

from llmperf.domain.telemetry import GpuReading, HostReading, ServerReading


class GpuSource(Protocol):
    def read(self) -> GpuReading | None:
        """قراءة فورية؛ None تعني أن كرت الشاشة غير متاح الآن."""
        ...


class HostSource(Protocol):
    def read(self) -> HostReading: ...


class ServerProbe(Protocol):
    async def read(self) -> ServerReading: ...
