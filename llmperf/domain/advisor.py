"""المستشار: توصيات مبنية على حالة الجهاز الفعلية، كل توصية برمز ومعاملات تترجمها الواجهة.

القواعد نقية بالكامل؛ ما يمكن للبرنامج إصلاحه يحمل "action"، وما يحتاج تدخلًا يدويًا
(مثل XMP في BIOS) يأتي بلا إجراء مع شرح.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from llmperf.domain.telemetry import TelemetrySample, ThrottleReason, primary_bottleneck

BALANCED_PLAN = "381b4222-f694-41f0-9685-ff5bb260df2e"
HIGH_PERFORMANCE_PLAN = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"

VRAM_HEADROOM_MB = 1024
RAM_PRESSURE_RATIO = 0.90
SWAP_ALERT_MB = 1024
HUGE_CONTEXT = 131072
HOT_GPU_C = 75

Severity = Literal["warn", "info"]
_PART_SPEED = re.compile(r"(?<!\d)(4[0-9]{3}|5[0-9]{3}|6[0-9]{3}|7[0-9]{3}|8[0-9]{3})(?!\d)")


@dataclass(frozen=True)
class Advice:
    code: str
    severity: Severity
    params: dict[str, object] = field(default_factory=dict)
    action: str | None = None


@dataclass(frozen=True)
class AdvisorInputs:
    sample: TelemetrySample | None
    power_plan: str
    ram_configured_mhz: int | None
    ram_rated_mhz: int | None
    competing_servers: list[str]


def rated_ram_mhz(part_number: str) -> int | None:
    """السرعة المقننة من رقم القطعة (مثل AX5U6000... أو ...M2B5600C36)."""
    match = _PART_SPEED.search(part_number)
    return int(match.group(1)) if match else None


def advise(data: AdvisorInputs) -> list[Advice]:
    items: list[Advice] = []
    if data.power_plan == BALANCED_PLAN:
        items.append(Advice("power.balanced_plan", "warn", action="power_plan_high"))
    if (
        data.ram_configured_mhz
        and data.ram_rated_mhz
        and data.ram_configured_mhz < data.ram_rated_mhz
    ):
        items.append(
            Advice(
                "ram.below_rated",
                "warn",
                {"configured": data.ram_configured_mhz, "rated": data.ram_rated_mhz},
            )
        )
    if data.competing_servers:
        items.append(
            Advice("servers.competing", "warn", {"servers": "، ".join(data.competing_servers)})
        )
    if data.sample is not None:
        items.extend(_sample_advice(data.sample))
    # التحذيرات أولًا ثم المعلومات، مع الحفاظ على ترتيب الإضافة داخل كل فئة
    return sorted(items, key=lambda advice: advice.severity != "warn")


def _sample_advice(sample: TelemetrySample) -> list[Advice]:
    items: list[Advice] = []
    gpu, host, server = sample.gpu, sample.host, sample.server
    if gpu is not None:
        free = gpu.vram_total_mb - gpu.vram_used_mb
        if free < VRAM_HEADROOM_MB:
            items.append(Advice("vram.low_headroom", "warn", {"free_mb": free}))
        if gpu.temp_c >= HOT_GPU_C:
            items.append(Advice("gpu.hot", "warn", {"temp_c": gpu.temp_c}))
        if primary_bottleneck(gpu.throttle) is ThrottleReason.SW_POWER_CAP:
            items.append(Advice("gpu.power_capped", "info", {"limit_w": round(gpu.power_limit_w)}))
    ram_ratio = host.ram_used_mb / host.ram_total_mb if host.ram_total_mb else 0
    if host.swap_used_mb >= SWAP_ALERT_MB and ram_ratio >= RAM_PRESSURE_RATIO:
        items.append(Advice("ram.swapping", "warn", {"swap_mb": host.swap_used_mb}))
    if server.n_ctx is not None and server.n_ctx >= HUGE_CONTEXT:
        items.append(Advice("context.huge", "info", {"n_ctx": server.n_ctx}))
    return items
