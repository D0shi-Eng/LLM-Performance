"""مصادر وهمية حتمية لوضع LLMPERF_FAKE=1: للتطوير واختبارات E2E دون كرت أو خادم."""

from __future__ import annotations

import math
import time
from collections.abc import Callable

from llmperf.domain.telemetry import (
    GpuReading,
    HostReading,
    Ownership,
    ServerReading,
    ServerStatus,
    ThrottleReason,
)

Clock = Callable[[], float]


class FakeGpuSource:
    """حرارة بين 40 و46°C (تحت عتبة المختبر 50°C)، واختناق بحد الطاقة في الثواني الزوجية."""

    def __init__(self, now: Clock = time.time) -> None:
        self._now = now

    def read(self) -> GpuReading:
        second = int(self._now())
        throttled = second % 2 == 0
        return GpuReading(
            name="NVIDIA GeForce RTX 5060 Ti (fake)",
            util_pct=96 if throttled else 88,
            vram_used_mb=7400,
            vram_total_mb=16311,
            temp_c=40 + second % 7,
            power_w=178.0 if throttled else 151.5,
            power_limit_w=180.0,
            clock_gr_mhz=2790,
            clock_mem_mhz=13801,
            fan_pct=57,
            throttle=frozenset({ThrottleReason.SW_POWER_CAP}) if throttled else frozenset(),
        )


class FakeHostSource:
    def read(self) -> HostReading:
        return HostReading(
            cpu_pct=12.5,
            cpu_per_core=(10.0, 15.0),
            ram_used_mb=29500,
            ram_total_mb=32452,
            swap_used_mb=515,
        )


class FakeServerProbe:
    """خادم خارجي جاهز بسرعة توليد متموجة حول 40 توكن/ث."""

    def __init__(self, now: Clock = time.time) -> None:
        self._now = now

    async def read(self) -> ServerReading:
        return ServerReading(
            status=ServerStatus.READY,
            ownership=Ownership.EXTERNAL,
            base_url="http://127.0.0.1:8080",
            build="b10683-d8f26eec7",
            model_alias="bonsai-2-27b",
            n_ctx=16384,
            slots_busy=1,
            gen_tok_s=round(40 + 4 * math.sin(self._now() / 5), 2),
            prompt_tok_s_avg=None,
            n_tokens_max=None,
            metrics_enabled=False,
            last_gen_tok_s=44.6,
        )
