"""مرشحو الضبط التلقائي: تغيير واحد في كل مرشح حتى يُنسب أي فرق إلى سببه.

الترتيب حسب الأثر المتوقع: حجم الدفعة الفعلية (-ub) أولًا لأنه يحكم سرعة معالجة
الطلب، ثم نوع ذاكرة KV (الجودة مقابل الذاكرة)، ثم مضاعفة السياق.
"""

from __future__ import annotations

from dataclasses import dataclass

from llmperf.domain.profile import ModelProfile, with_flag

UBATCH_SIZES = (1024, 2048)
QUALITY_KV = "q8_0"
_CTX_FLAGS = ("-c", "--ctx-size")
_KV_K_FLAGS = ("--cache-type-k", "-ctk")
_KV_V_FLAGS = ("--cache-type-v", "-ctv")
_DEFAULT_CTX = 4096
_DEFAULT_UBATCH = 512


@dataclass(frozen=True)
class Candidate:
    name: str
    profile: ModelProfile


def tuning_candidates(base: ModelProfile) -> list[Candidate]:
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
    return candidates
