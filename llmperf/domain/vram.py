"""تقدير ذاكرة كرت الشاشة اللازمة لتشغيل نموذج قبل تحميله.

التقدير = الأوزان + معالج الصور (إن كان على الكرت) + ذاكرة KV + هامش ثابت للحسابات.
في المعماريات الهجينة (طبقات انتباه كامل كل N طبقة) لا تحتاج إلا طبقات الانتباه
إلى KV؛ وقد يبقى التقدير تقريبيًا، لذلك تُقاس الذاكرة الفعلية بعد كل تحميل.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

MIB = 2**20
COMPUTE_OVERHEAD_MB = 512
DEFAULT_HEADROOM_MB = 1024

# بايت لكل عنصر في ذاكرة KV حسب نوعها (كتل q8_0: 34 بايت/32، q4_0: 18 بايت/32)
KV_BYTES: dict[str, float] = {"f16": 2.0, "q8_0": 34 / 32, "q4_0": 18 / 32}


@dataclass(frozen=True)
class ModelGeometry:
    n_layers: int
    n_kv_heads: int
    head_dim_k: int
    head_dim_v: int
    n_attention_layers: int
    # عدد الخبراء في نماذج MoE؛ صفر للنماذج الكثيفة
    n_experts: int = 0


@dataclass(frozen=True)
class VramEstimate:
    weights_mb: int
    mmproj_mb: int
    kv_mb: int
    overhead_mb: int
    total_mb: int


def geometry_from_metadata(meta: Mapping[str, object]) -> ModelGeometry:
    arch = str(meta["general.architecture"])

    def number(name: str) -> int | None:
        value = meta.get(f"{arch}.{name}")
        return None if value is None else int(value)  # type: ignore[call-overload]

    n_layers = number("block_count") or 0
    kv_heads = meta.get(f"{arch}.attention.head_count_kv")
    if isinstance(kv_heads, list):
        # عدد رؤوس KV لكل طبقة؛ الصفر يعني طبقة بلا انتباه
        n_kv_heads = max(int(h) for h in kv_heads)
        n_attention_layers = sum(1 for h in kv_heads if int(h) > 0)
    else:
        n_kv_heads = number("attention.head_count_kv") or 0
        interval = number("full_attention_interval")
        n_attention_layers = n_layers // interval if interval else n_layers

    def head_dim(name: str) -> int:
        explicit = number(name)
        if explicit:
            return explicit
        return (number("embedding_length") or 0) // (number("attention.head_count") or 1)

    return ModelGeometry(
        n_layers=n_layers,
        n_kv_heads=n_kv_heads,
        head_dim_k=head_dim("attention.key_length"),
        head_dim_v=head_dim("attention.value_length"),
        n_attention_layers=n_attention_layers,
        n_experts=number("expert_count") or 0,
    )


def estimate_vram(
    geometry: ModelGeometry,
    model_bytes: int,
    mmproj_bytes: int,
    n_ctx: int,
    kv_k: str,
    kv_v: str,
    mmproj_on_gpu: bool,
) -> VramEstimate:
    """n_ctx هو السياق الكلي للخادم؛ llama-server يقسمه على الـslots فلا يتضاعف مع -np."""
    per_token = geometry.n_kv_heads * (
        geometry.head_dim_k * KV_BYTES[kv_k] + geometry.head_dim_v * KV_BYTES[kv_v]
    )
    kv_bytes = geometry.n_attention_layers * n_ctx * per_token
    weights_mb = math.ceil(model_bytes / MIB)
    mmproj_mb = math.ceil(mmproj_bytes / MIB) if mmproj_on_gpu else 0
    kv_mb = math.ceil(kv_bytes / MIB)
    total = weights_mb + mmproj_mb + kv_mb + COMPUTE_OVERHEAD_MB
    return VramEstimate(weights_mb, mmproj_mb, kv_mb, COMPUTE_OVERHEAD_MB, total)


# حصة أوزان الخبراء من نموذج MoE تقريبًا؛ الباقي (انتباه، تضمين) يبقى على الكرت دائمًا
MOE_EXPERT_SHARE = 0.85


def gpu_weight_bytes(model_bytes: int, geometry: ModelGeometry, cpu_moe_layers: int) -> int:
    """أوزان الكرت بعد إبقاء خبراء أول N طبقة في الرام (--n-cpu-moe)؛ تقدير لا قياس."""
    if geometry.n_experts <= 1 or cpu_moe_layers <= 0 or geometry.n_layers <= 0:
        return model_bytes
    layers = min(cpu_moe_layers, geometry.n_layers)
    return int(model_bytes * (1 - MOE_EXPERT_SHARE * layers / geometry.n_layers))


def fits(
    estimate: VramEstimate,
    total_mb: int,
    other_used_mb: int,
    headroom_mb: int = DEFAULT_HEADROOM_MB,
) -> bool:
    return estimate.total_mb <= total_mb - other_used_mb - headroom_mb


def free_mb(total_mb: int, other_used_mb: int, headroom_mb: int = DEFAULT_HEADROOM_MB) -> int:
    return max(0, total_mb - other_used_mb - headroom_mb)
