"""مرشحو الضبط التلقائي: تغيير واحد في كل مرشح حتى يُنسب أي فرق إلى سببه.

الترتيب حسب الأثر المتوقع: حجم الدفعة الفعلية (-ub) أولًا لأنه يحكم سرعة معالجة
الطلب، ثم نوع ذاكرة KV (الجودة مقابل الذاكرة)، ثم مضاعفة السياق.
"""

from __future__ import annotations

from dataclasses import dataclass

from llmperf.domain.profile import ModelProfile, with_flag
from llmperf.domain.vram import ModelGeometry

UBATCH_SIZES = (1024, 2048)
QUALITY_KV = "q8_0"
_CTX_FLAGS = ("-c", "--ctx-size")
_KV_K_FLAGS = ("--cache-type-k", "-ctk")
_KV_V_FLAGS = ("--cache-type-v", "-ctv")
_DEFAULT_CTX = 4096
_DEFAULT_UBATCH = 512
_CPU_MOE_FLAGS = ("--n-cpu-moe", "-ncmoe")
_DRAFT_FLAGS = ("-md", "--model-draft")
_DRAFT_MAX = "--draft-max"
DRAFT_DEFAULT_MAX = 16
DRAFT_MAX_VARIANTS = (8, 32)


@dataclass(frozen=True)
class Candidate:
    name: str
    profile: ModelProfile


def tuning_candidates(
    base: ModelProfile,
    geometry: ModelGeometry | None = None,
    draft_model: str | None = None,
) -> list[Candidate]:
    """تغيير واحد لكل مرشح؛ مرشحو MoE والمسودة يظهرون فقط حين يكون لهم معنى لهذا النموذج."""
    flags = base.flags
    candidates = [Candidate("baseline", base)]

    current_ub = int(flags.get("-ub", flags.get("--ubatch-size", _DEFAULT_UBATCH)))
    for size in UBATCH_SIZES:
        if size > current_ub:
            # الدفعة المنطقية يجب ألا تقل عن الفعلية وإلا تجاهل الخادم الزيادة
            batch = max(size, int(flags.get("-b", flags.get("--batch-size", 0))))
            profile = with_flag(with_flag(base, "-ub", size), "-b", batch)
            candidates.append(Candidate(f"ub-{size}", profile))

    # الخيار قد يُكتب بالاسم الطويل أو المختصر؛ نعدّل الموجود ولا نضيف نسخة ثانية منه
    k_key = next((key for key in _KV_K_FLAGS if key in flags), _KV_K_FLAGS[0])
    v_key = next((key for key in _KV_V_FLAGS if key in flags), _KV_V_FLAGS[0])
    if (flags.get(k_key), flags.get(v_key)) != (QUALITY_KV, QUALITY_KV):
        quality = with_flag(with_flag(base, k_key, QUALITY_KV), v_key, QUALITY_KV)
        candidates.append(Candidate(f"kv-{QUALITY_KV}", quality))

    ctx_key = next((key for key in _CTX_FLAGS if key in flags), "-c")
    doubled = int(flags.get(ctx_key, _DEFAULT_CTX)) * 2
    candidates.append(Candidate(f"ctx-{doubled}", with_flag(base, ctx_key, doubled)))
    candidates.extend(_moe_candidates(base, geometry))
    candidates.extend(_draft_candidates(base, draft_model))
    return candidates


def _moe_candidates(base: ModelProfile, geometry: ModelGeometry | None) -> list[Candidate]:
    """خبراء أكثر على الكرت أسرع إن اتسعت الذاكرة؛ فحص الملاءمة يحذف ما لا يتسع."""
    if geometry is None or geometry.n_experts <= 1:
        return []
    key = next((k for k in _CPU_MOE_FLAGS if k in base.flags), None)
    current = int(base.flags[key]) if key else 0
    if key is None or current <= 0:
        # كل الخبراء على الكرت أصلًا: هذا الأسرع، لا شيء نجربه
        return []
    halves = [current // 2] if current // 2 > 0 else []
    found = [Candidate(f"moe-cpu-{n}", with_flag(base, key, n)) for n in halves]
    found.append(Candidate("moe-cpu-0", with_flag(base, key, None)))
    return found


def _draft_candidates(base: ModelProfile, draft_model: str | None) -> list[Candidate]:
    present = next((k for k in _DRAFT_FLAGS if k in base.flags), None)
    if present is not None:
        current = int(base.flags.get(_DRAFT_MAX, DRAFT_DEFAULT_MAX))
        return [
            Candidate(f"draft-max-{n}", with_flag(base, _DRAFT_MAX, n))
            for n in DRAFT_MAX_VARIANTS
            if n != current
        ]
    if not draft_model:
        return []
    # المسودة كاملة على الكرت؛ وإلا يضيع مكسب التفكيك التنبؤي في نقل البيانات
    drafted = with_flag(with_flag(base, "-md", draft_model), "-ngld", 999)
    return [Candidate("draft", with_flag(drafted, _DRAFT_MAX, DRAFT_DEFAULT_MAX))]
