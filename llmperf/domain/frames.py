"""إحصاءات الإطارات من أزمنة الإطار (ميلي ثانية) كما يلتقطها PresentMon.

"أدنى 1%" هنا = 1000 ÷ زمن الإطار عند المئين 99 (وبالمثل 0.1%)، وهو التعريف الشائع
في أدوات القياس؛ يكشف التقطيع الذي يخفيه متوسط الإطارات.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

MIN_FRAMES = 30
# إطار أطول من 2.5 ضعف الوسيط يُحسّ كتقطيع واضح
STUTTER_FACTOR = 2.5


@dataclass(frozen=True)
class FrameStats:
    frames: int
    duration_s: float
    avg_fps: float
    low_1_fps: float
    low_01_fps: float
    p50_ms: float
    p99_ms: float
    stutters: int


def frame_stats(frame_ms: Sequence[float]) -> FrameStats | None:
    """None إن كانت العينة أصغر من أن تعطي رقمًا موثوقًا."""
    times = sorted(t for t in frame_ms if t > 0 and math.isfinite(t))
    if len(times) < MIN_FRAMES:
        return None
    total_ms = sum(times)
    p50 = _percentile(times, 50)
    p99 = _percentile(times, 99)
    p999 = _percentile(times, 99.9)
    return FrameStats(
        frames=len(times),
        duration_s=total_ms / 1000,
        avg_fps=1000 * len(times) / total_ms,
        low_1_fps=1000 / p99,
        low_01_fps=1000 / p999,
        p50_ms=p50,
        p99_ms=p99,
        stutters=sum(1 for t in times if t > STUTTER_FACTOR * p50),
    )


def change_pct(before: float, after: float) -> float:
    return (after - before) / before * 100 if before else 0.0


def _percentile(ordered: Sequence[float], pct: float) -> float:
    # استيفاء خطي بين أقرب عينتين، مثل numpy الافتراضي
    rank = (len(ordered) - 1) * pct / 100
    low = math.floor(rank)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (rank - low)


CURVE_PERCENTILES = (50.0, 75.0, 90.0, 95.0, 99.0, 99.5, 99.9)


def downsample(frame_ms: Sequence[float], points: int = 600) -> list[float]:
    """يختصر السلسلة للرسم مع الإبقاء على أسوأ إطار في كل مقطع، فلا يختفي أي تقطيع."""
    if len(frame_ms) <= points:
        return list(frame_ms)
    size = len(frame_ms) / points
    return [
        max(frame_ms[int(i * size) : max(int((i + 1) * size), int(i * size) + 1)])
        for i in range(points)
    ]


def percentile_curve(frame_ms: Sequence[float]) -> list[tuple[float, float]]:
    """منحنى L: الإطارات/ث عند كل مئين؛ كلما هبط أسرع عند الطرف كان التقطيع أوضح."""
    times = sorted(t for t in frame_ms if t > 0 and math.isfinite(t))
    if len(times) < MIN_FRAMES:
        return []
    return [(pct, 1000 / _percentile(times, pct)) for pct in CURVE_PERCENTILES]
