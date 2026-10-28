"""قواعد القياس العادل: الملخص الإحصائي، بصمة البيئة، والحكم بين قياسين.

الحكم محافظ عمدًا: "تحسن" أو "تراجع" فقط إذا لم يتداخل مدى p10–p90 للقياسين
وكان الفرق 2% على الأقل؛ وإلا فالفرق داخل الضجيج ولا يُدّعى أي تحسن.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, fields
from statistics import median
from typing import Literal

Verdict = Literal["improved", "regressed", "no_difference"]


class BenchError(Exception):
    """فشل أثناء القياس برمز قابل للترجمة (الخادم لا يرد، لا توجد timings...)."""

    def __init__(self, code: str, **params: object) -> None:
        super().__init__(code)
        self.code = code
        self.params = params


@dataclass(frozen=True)
class BenchCase:
    prompt_tokens: int
    gen_tokens: int


DEFAULT_CASES: tuple[BenchCase, ...] = (
    BenchCase(512, 256),
    BenchCase(4096, 256),
    BenchCase(16384, 256),
)


@dataclass(frozen=True)
class IterationMetrics:
    ttft_ms: float
    prompt_tps: float
    gen_tps: float


@dataclass(frozen=True)
class Summary:
    median: float
    p10: float
    p90: float


@dataclass(frozen=True)
class EnvFingerprint:
    gpu_name: str
    driver: str
    build: str
    profile_hash: str
    ram_mhz: str
    power_plan: str


@dataclass(frozen=True)
class CaseResult:
    case: BenchCase
    iterations: list[IterationMetrics]
    ttft_ms: Summary
    prompt_tps: Summary
    gen_tps: Summary

    @classmethod
    def from_iterations(cls, case: BenchCase, iterations: list[IterationMetrics]) -> CaseResult:
        return cls(
            case=case,
            iterations=iterations,
            ttft_ms=summarize([i.ttft_ms for i in iterations]),
            prompt_tps=summarize([i.prompt_tps for i in iterations]),
            gen_tps=summarize([i.gen_tps for i in iterations]),
        )


RunStatus = Literal["completed", "cancelled", "failed"]


@dataclass(frozen=True)
class BenchRun:
    id: int | None
    created_at: float
    label: str
    target_url: str
    profile_id: str | None
    profile_version: int | None
    fingerprint: EnvFingerprint
    cases: list[CaseResult]
    skipped: list[BenchCase]
    temp_start_c: int | None
    temp_end_c: int | None
    throttle_seen: list[str]
    status: RunStatus
    error_code: str | None = None


def summarize(values: Sequence[float]) -> Summary:
    if not values:
        raise ValueError("no values to summarize")
    ordered = sorted(values)
    return Summary(
        median=round(median(ordered), 3),
        p10=round(_percentile(ordered, 0.10), 3),
        p90=round(_percentile(ordered, 0.90), 3),
    )


# أقل فرق له معنى عملي؛ تحته يُعد الفرق ضجيجًا حتى لو انفصل المدى إحصائيًا
MIN_EFFECT = 0.02


def verdict(
    before: Summary, after: Summary, higher_is_better: bool, min_effect: float = MIN_EFFECT
) -> Verdict:
    """حكم بشرطين: لا تداخل بين p10–p90، وفرق الوسيطين لا يقل عن min_effect."""
    if before.median and abs(after.median - before.median) / abs(before.median) < min_effect:
        return "no_difference"
    if after.p10 > before.p90:
        return "improved" if higher_is_better else "regressed"
    if after.p90 < before.p10:
        return "regressed" if higher_is_better else "improved"
    return "no_difference"


def fingerprint_mismatches(
    a: EnvFingerprint, b: EnvFingerprint, varied: Iterable[str] = ("profile_hash",)
) -> list[str]:
    """الحقول التي اختلفت بين البيئتين عدا المتغير المقصود؛ قائمة فارغة = مقارنة صالحة."""
    skip = set(varied)
    return [
        f.name
        for f in fields(EnvFingerprint)
        if f.name not in skip and getattr(a, f.name) != getattr(b, f.name)
    ]


def cases_for(n_ctx: int, cases: Sequence[BenchCase]) -> tuple[list[BenchCase], list[BenchCase]]:
    """يفصل الحالات التي تتسع في سياق الخادم عن التي لا تتسع (تُستبعد ويُذكر ذلك)."""
    kept = [c for c in cases if c.prompt_tokens + c.gen_tokens <= n_ctx]
    skipped = [c for c in cases if c not in kept]
    return kept, skipped


def _percentile(ordered: Sequence[float], fraction: float) -> float:
    position = fraction * (len(ordered) - 1)
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (position - lower) * (ordered[upper] - ordered[lower])


@dataclass(frozen=True)
class CaseComparison:
    case: BenchCase
    ttft_ms: Verdict
    prompt_tps: Verdict
    gen_tps: Verdict
    before: CaseResult
    after: CaseResult


@dataclass(frozen=True)
class Comparison:
    mismatches: list[str]
    cases: list[CaseComparison]
    valid: bool


def compare_runs(before: BenchRun, after: BenchRun) -> Comparison:
    """مقارنة صالحة فقط إذا اكتمل القياسان وتطابقت بيئتاهما عدا الإعداد المقصود."""
    mismatches = fingerprint_mismatches(before.fingerprint, after.fingerprint)
    after_by_case = {result.case: result for result in after.cases}
    cases = [
        CaseComparison(
            case=result.case,
            ttft_ms=verdict(result.ttft_ms, other.ttft_ms, higher_is_better=False),
            prompt_tps=verdict(result.prompt_tps, other.prompt_tps, higher_is_better=True),
            gen_tps=verdict(result.gen_tps, other.gen_tps, higher_is_better=True),
            before=result,
            after=other,
        )
        for result in before.cases
        if (other := after_by_case.get(result.case)) is not None
    ]
    complete = before.status == "completed" and after.status == "completed"
    return Comparison(mismatches, cases, valid=complete and not mismatches and bool(cases))
