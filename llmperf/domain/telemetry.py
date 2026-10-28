"""نموذج القياس الحي: قراءات كرت الشاشة والمضيف والخادم، وفك أسباب الاختناق.

هذه الوحدة نقية تمامًا (بلا IO) حتى تُختبر وتُعاد استخدامها في كل الطبقات.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any


class ThrottleReason(StrEnum):
    """أسباب خفض تردد كرت الشاشة كما يكشفها NVML."""

    GPU_IDLE = "gpu_idle"
    APP_CLOCKS = "app_clocks"
    SW_POWER_CAP = "sw_power_cap"
    HW_SLOWDOWN = "hw_slowdown"
    SYNC_BOOST = "sync_boost"
    SW_THERMAL = "sw_thermal"
    HW_THERMAL = "hw_thermal"
    HW_POWER_BRAKE = "hw_power_brake"


# قيم البتات مطابقة لثوابت nvmlClocksEventReason* في NVML
THROTTLE_BITS: dict[int, ThrottleReason] = {
    0x1: ThrottleReason.GPU_IDLE,
    0x2: ThrottleReason.APP_CLOCKS,
    0x4: ThrottleReason.SW_POWER_CAP,
    0x8: ThrottleReason.HW_SLOWDOWN,
    0x10: ThrottleReason.SYNC_BOOST,
    0x20: ThrottleReason.SW_THERMAL,
    0x40: ThrottleReason.HW_THERMAL,
    0x80: ThrottleReason.HW_POWER_BRAKE,
}

# الأولوية من الأخطر إلى الأخف؛ الخمول ليس اختناقًا فلا يظهر هنا
_BOTTLENECK_PRIORITY: tuple[ThrottleReason, ...] = (
    ThrottleReason.HW_THERMAL,
    ThrottleReason.SW_THERMAL,
    ThrottleReason.HW_POWER_BRAKE,
    ThrottleReason.HW_SLOWDOWN,
    ThrottleReason.SW_POWER_CAP,
    ThrottleReason.APP_CLOCKS,
    ThrottleReason.SYNC_BOOST,
)


def decode_throttle_reasons(mask: int) -> frozenset[ThrottleReason]:
    """يحوّل قناع البتات من NVML إلى مجموعة أسباب؛ البتات المجهولة تُهمل."""
    return frozenset(reason for bit, reason in THROTTLE_BITS.items() if mask & bit)


def primary_bottleneck(reasons: frozenset[ThrottleReason]) -> ThrottleReason | None:
    """يُرجع السبب الأهم الذي يحدّ الأداء الآن، أو None إن لم يوجد اختناق فعلي."""
    return next((reason for reason in _BOTTLENECK_PRIORITY if reason in reasons), None)


@dataclass(frozen=True)
class GpuReading:
    name: str
    util_pct: int
    vram_used_mb: int
    vram_total_mb: int
    temp_c: int
    power_w: float
    power_limit_w: float
    clock_gr_mhz: int
    clock_mem_mhz: int
    fan_pct: int | None
    throttle: frozenset[ThrottleReason]


@dataclass(frozen=True)
class HostReading:
    cpu_pct: float
    cpu_per_core: tuple[float, ...]
    ram_used_mb: int
    ram_total_mb: int
    swap_used_mb: int


class ServerStatus(StrEnum):
    DOWN = "down"
    LOADING = "loading"
    READY = "ready"
    ERROR = "error"


class Ownership(StrEnum):
    """من يملك دورة حياة الخادم: الأداة نفسها أم جهة خارجية (مراقبة فقط)."""

    EXTERNAL = "external"
    OWNED = "owned"


@dataclass(frozen=True)
class SlotInfo:
    id: int
    id_task: int
    n_ctx: int
    is_processing: bool
    n_decoded: int


@dataclass(frozen=True)
class ServerReading:
    status: ServerStatus
    ownership: Ownership
    base_url: str
    build: str | None
    model_alias: str | None
    n_ctx: int | None
    slots_busy: int | None
    gen_tok_s: float | None
    prompt_tok_s_avg: float | None
    n_tokens_max: int | None
    metrics_enabled: bool
    # متوسط سرعة التوليد للطلب الجاري أو الأخير؛ يبقى معروضًا حين يصبح الخادم خاملًا
    last_gen_tok_s: float | None = None


@dataclass(frozen=True)
class TelemetrySample:
    t: float
    gpu: GpuReading | None
    host: HostReading
    server: ServerReading


def sample_to_dict(sample: TelemetrySample) -> dict[str, Any]:
    """يحوّل العيّنة إلى قاموس جاهز لـJSON بنفس الأسماء التي تستهلكها الواجهة."""
    gpu: dict[str, Any] | None = None
    if sample.gpu is not None:
        gpu = asdict(sample.gpu)
        gpu["throttle"] = sorted(str(reason) for reason in sample.gpu.throttle)
        bottleneck = primary_bottleneck(sample.gpu.throttle)
        gpu["bottleneck"] = str(bottleneck) if bottleneck else None
    host = asdict(sample.host)
    host["cpu_per_core"] = list(sample.host.cpu_per_core)
    server = asdict(sample.server)
    server["status"] = str(sample.server.status)
    server["ownership"] = str(sample.server.ownership)
    return {"t": sample.t, "gpu": gpu, "host": host, "server": server}
