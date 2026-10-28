"""قراءة المعالج والرام وملف التبادل عبر psutil."""

from __future__ import annotations

from statistics import fmean
from types import ModuleType
from typing import Any

import psutil

from llmperf.domain.telemetry import HostReading

_MIB = 2**20


class PsutilHost:
    """مصدر HostSource؛ القراءة الأولى للمعالج قد تكون صفرًا (سلوك psutil المعروف)."""

    def __init__(self, ps: ModuleType | Any = psutil) -> None:
        self._ps = ps

    def read(self) -> HostReading:
        per_core = tuple(float(v) for v in self._ps.cpu_percent(interval=None, percpu=True))
        memory = self._ps.virtual_memory()
        return HostReading(
            cpu_pct=round(fmean(per_core), 1) if per_core else 0.0,
            cpu_per_core=per_core,
            ram_used_mb=int((memory.total - memory.available) // _MIB),
            ram_total_mb=int(memory.total // _MIB),
            swap_used_mb=int(self._ps.swap_memory().used // _MIB),
        )
