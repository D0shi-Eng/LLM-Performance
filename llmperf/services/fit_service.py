"""تقييم ملف الإعدادات مقابل ذاكرة كرت الشاشة المتاحة الآن."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from llmperf.domain.profile import ModelProfile
from llmperf.domain.vram import (
    ModelGeometry,
    VramEstimate,
    estimate_vram,
    fits,
    free_mb,
    geometry_from_metadata,
    gpu_weight_bytes,
)
from llmperf.services.server_supervisor import FitResult

# القيم الافتراضية لـ llama-server عند غياب الخيار
DEFAULT_CTX = 4096
DEFAULT_KV_TYPE = "f16"

_CTX_FLAGS = ("-c", "--ctx-size")
_KV_K_FLAGS = ("--cache-type-k", "-ctk")
_KV_V_FLAGS = ("--cache-type-v", "-ctv")
_CPU_MOE_FLAGS = ("--n-cpu-moe", "-ncmoe")
_DRAFT_FLAGS = ("-md", "--model-draft")
_NO_MMPROJ_OFFLOAD = "--no-mmproj-offload"

GpuTotals = tuple[int, int]  # (الإجمالي، المستخدم الآن) بالميغابايت


@dataclass(frozen=True)
class ProfileFit:
    estimate: VramEstimate
    total_mb: int | None
    free_mb: int | None
    fits: bool | None  # None: لا نعرف لأن الكرت غير مقروء


class FitService:
    def __init__(
        self,
        read_metadata: Callable[[Path], Mapping[str, object]],
        gpu_totals: Callable[[], GpuTotals | None],
    ) -> None:
        self._read_metadata = read_metadata
        self._gpu_totals = gpu_totals
        self._cache: dict[tuple[Path, float], Mapping[str, object]] = {}

    def evaluate(self, profile: ModelProfile) -> ProfileFit:
        flags = profile.flags
        mmproj_bytes = profile.mmproj.stat().st_size if profile.mmproj else 0
        geometry = self.geometry(profile)
        cpu_moe = int(_first(flags, _CPU_MOE_FLAGS, 0))
        weights = gpu_weight_bytes(profile.model.stat().st_size, geometry, cpu_moe)
        estimate = estimate_vram(
            geometry,
            # نموذج المسودة (التفكيك التنبؤي) يُحمَّل على الكرت أيضًا
            model_bytes=weights + _draft_bytes(flags),
            mmproj_bytes=mmproj_bytes,
            n_ctx=int(_first(flags, _CTX_FLAGS, DEFAULT_CTX)),
            kv_k=str(_first(flags, _KV_K_FLAGS, DEFAULT_KV_TYPE)),
            kv_v=str(_first(flags, _KV_V_FLAGS, DEFAULT_KV_TYPE)),
            mmproj_on_gpu=profile.mmproj is not None and not flags.get(_NO_MMPROJ_OFFLOAD),
        )
        totals = self._gpu_totals()
        if totals is None:
            return ProfileFit(estimate, None, None, None)
        total, used = totals
        return ProfileFit(estimate, total, free_mb(total, used), fits(estimate, total, used))

    def geometry(self, profile: ModelProfile) -> ModelGeometry:
        return geometry_from_metadata(self._metadata(profile.model))

    def check(self, profile: ModelProfile) -> FitResult:
        """صيغة المشرف: كرت غير مقروء لا يمنع هنا؛ بوابة المستشعر تتولى ذلك."""
        fit = self.evaluate(profile)
        return FitResult(
            fits=fit.fits is not False,
            need_mb=fit.estimate.total_mb,
            free_mb=fit.free_mb or 0,
        )

    def _metadata(self, path: Path) -> Mapping[str, object]:
        key = (path, path.stat().st_mtime)
        if key not in self._cache:
            self._cache[key] = self._read_metadata(path)
        return self._cache[key]


def _first(flags: Mapping[str, object], names: tuple[str, ...], default: object) -> object:
    return next((flags[name] for name in names if name in flags), default)


def _draft_bytes(flags: Mapping[str, object]) -> int:
    draft = _first(flags, _DRAFT_FLAGS, None)
    if not isinstance(draft, str):
        return 0
    path = Path(draft)
    return path.stat().st_size if path.is_file() else 0
