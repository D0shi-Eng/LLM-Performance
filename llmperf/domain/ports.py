"""منافذ القراءة: العقود التي تنفّذها المحوّلات وتستهلكها الخدمات."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Protocol

from llmperf.domain.telemetry import GpuReading, HostReading, Ownership, ServerReading


class GpuSource(Protocol):
    def read(self) -> GpuReading | None:
        """قراءة فورية؛ None تعني أن كرت الشاشة غير متاح الآن."""
        ...


class HostSource(Protocol):
    def read(self) -> HostReading: ...


class ServerProbe(Protocol):
    async def read(self) -> ServerReading: ...


class ManagedProcess(Protocol):
    """عملية خادم شغّلتها الأداة."""

    @property
    def pid(self) -> int: ...

    def poll(self) -> int | None: ...

    def terminate_and_wait(self, timeout_s: float) -> int | None: ...


class ProcessLauncher(Protocol):
    def launch(self, argv: Sequence[str], log_sink: Callable[[str], None]) -> ManagedProcess: ...


class ProbeTarget(Protocol):
    """توجيه المراقبة إلى الخادم المملوك ثم إعادتها للخارجي."""

    def target(self, url: str, ownership: Ownership) -> None: ...

    def reset(self) -> None: ...
