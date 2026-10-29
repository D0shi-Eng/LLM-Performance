"""ملخص حساسات الكرت أثناء جلسة التقاط: يربط هبوط الإطارات بسببه (حرارة، طاقة، تردد)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from llmperf.domain.telemetry import TelemetrySample


@dataclass(frozen=True)
class SensorSummary:
    samples: int
    gpu_temp_avg_c: float
    gpu_temp_max_c: int
    gpu_clock_avg_mhz: float
    gpu_power_avg_w: float
    gpu_util_avg_pct: float
    throttled: bool


def summarize(samples: Sequence[TelemetrySample]) -> SensorSummary | None:
    readings = [s.gpu for s in samples if s.gpu is not None]
    if not readings:
        return None
    count = len(readings)
    return SensorSummary(
        samples=count,
        gpu_temp_avg_c=sum(r.temp_c for r in readings) / count,
        gpu_temp_max_c=max(r.temp_c for r in readings),
        gpu_clock_avg_mhz=sum(r.clock_gr_mhz for r in readings) / count,
        gpu_power_avg_w=sum(r.power_w for r in readings) / count,
        gpu_util_avg_pct=sum(r.util_pct for r in readings) / count,
        throttled=any(r.throttle for r in readings),
    )
