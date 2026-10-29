"""الضبط التلقائي: يجرّب مرشحين بتغيير واحد لكل منهم ويقيس كلًا منهم فعليًا.

لكل مرشح: فحص الذاكرة ← تشغيل خادم مملوك ← قياس الذاكرة الفعلية ← قياس عادل
(حالة واحدة 4096→128 بثلاثة تكرارات، Ruling R7) ← إيقاف. التوصية تتطلب تحسنًا
حقيقيًا (حكم "improved") في التوليد أو معالجة الطلب دون تراجع في أي منهما؛
وإلا تبقى التوصية على الإعداد الحالي.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Literal, Protocol

from llmperf.domain.bench import MIN_EFFECT, BenchCase, BenchRun, Summary, verdict
from llmperf.domain.ports import GpuSource
from llmperf.domain.profile import ModelProfile, profile_hash
from llmperf.domain.tuning import Candidate, tuning_candidates
from llmperf.domain.vram import ModelGeometry
from llmperf.services.bench_lab import BenchRefused, BenchRequest
from llmperf.services.fit_service import ProfileFit
from llmperf.services.server_supervisor import StartRefused, SupervisorSnapshot, SupervisorState

_log = logging.getLogger(__name__)

TUNE_CASE = BenchCase(4096, 128)
TUNE_REPEATS = 3
DEFAULT_TRIALS = 5

TrialStatus = Literal["measured", "skipped_no_fit", "failed", "cancelled"]


class SupervisorLike(Protocol):
    def preflight(self, profile: ModelProfile) -> None: ...

    async def start(self, profile: ModelProfile) -> SupervisorSnapshot: ...

    async def stop(self) -> object: ...


class LabLike(Protocol):
    async def run(self, request: BenchRequest) -> BenchRun: ...

    def cancel(self) -> None: ...


class ProfileSink(Protocol):
    def save_new_version(self, profile: ModelProfile) -> ModelProfile: ...


@dataclass(frozen=True)
class Trial:
    name: str
    flags: dict[str, object]
    estimate_mb: int
    status: TrialStatus
    vram_mb: int | None = None
    gen_tps: Summary | None = None
    prompt_tps: Summary | None = None
    ttft_ms: Summary | None = None
    error_code: str | None = None


@dataclass(frozen=True)
class TuneReport:
    profile_id: str
    version: int
    running: bool
    planned: int
    trials: list[Trial]
    recommended: str | None
    # تغيّر خط الأساس بين أول الضبط وآخره (%)؛ قيمة كبيرة تعني أن الظروف تغيرت أثناء التجارب
    drift_pct: float | None = None
    drift_detected: bool = False


class TuneRefused(Exception):
    def __init__(self, code: str, **params: object) -> None:
        super().__init__(code)
        self.code = code
        self.params = params


@dataclass(frozen=True)
class TunerDeps:
    supervisor: SupervisorLike
    lab: LabLike
    evaluate_fit: Callable[[ModelProfile], ProfileFit]
    gpu: GpuSource
    profiles: ProfileSink
    # شكل النموذج (عدد الخبراء والطبقات) لمرشحي MoE؛ None يعطّل هؤلاء المرشحين
    geometry: Callable[[ModelProfile], ModelGeometry] | None = None


class Tuner:
    def __init__(self, deps: TunerDeps) -> None:
        self._deps = deps
        self._report: TuneReport | None = None
        self._candidates: dict[str, Candidate] = {}
        self._cancel_requested = False
        self._subscribers: set[asyncio.Queue[TuneReport]] = set()

    @property
    def running(self) -> bool:
        return self._report is not None and self._report.running

    def report(self) -> TuneReport | None:
        return self._report

    def cancel(self) -> None:
        if self.running:
            self._cancel_requested = True
            self._deps.lab.cancel()

    def preflight(self, base: ModelProfile) -> None:
        if self.running:
            raise TuneRefused("tune.busy")
        try:
            self._deps.supervisor.preflight(base)
        except StartRefused as refused:
            raise TuneRefused(refused.code, **refused.params) from refused

    async def run(
        self,
        base: ModelProfile,
        max_trials: int = DEFAULT_TRIALS,
        draft_model: str | None = None,
    ) -> TuneReport:
        self.preflight(base)
        geometry = self._deps.geometry(base) if self._deps.geometry else None
        candidates = tuning_candidates(base, geometry, draft_model)[: max(1, max_trials)]
        self._candidates = {c.name: c for c in candidates}
        self._cancel_requested = False
        trials: list[Trial] = []
        self._update(base, trials, len(candidates), running=True)
        _log.info("Tuning %s v%s with %d candidates", base.id, base.version, len(candidates))
        try:
            for candidate in candidates:
                trial = await self._try(candidate)
                trials.append(trial)
                self._update(base, trials, len(candidates), running=True)
                # إلغاء أو رفض (الكرت ساخن، خادم آخر بدأ): متابعة التجارب لن تكون عادلة
                if trial.status == "cancelled" or self._cancel_requested or _refused(trial):
                    break
        except Exception:
            self._update(base, trials, len(candidates), running=False)
            raise
        cancelled = any(t.status == "cancelled" for t in trials) or self._cancel_requested
        drift = None if cancelled else await self._baseline_drift(candidates[0], trials)
        drifted = drift is not None and abs(drift) >= MIN_EFFECT * 100
        recommended = None if cancelled or drifted else _recommend(trials)
        _log.info("Tuning finished: recommended=%s drift=%s%%", recommended, drift)
        return self._update(
            base,
            trials,
            len(candidates),
            running=False,
            recommended=recommended,
            drift_pct=drift,
            drift_detected=drifted,
        )

    async def _baseline_drift(self, baseline: Candidate, trials: list[Trial]) -> float | None:
        """يعيد قياس خط الأساس في النهاية؛ التجارب المتتالية تسخّن الكرت فتظلم المتأخرة."""
        first = trials[0] if trials else None
        measured = [t for t in trials if t.status == "measured"]
        if first is None or first.gen_tps is None or len(measured) < 2:
            return None
        recheck = await self._try(baseline)
        if recheck.gen_tps is None:
            return None
        return round((recheck.gen_tps.median / first.gen_tps.median - 1) * 100, 2)

    def apply(self, name: str) -> ModelProfile:
        trial = next(
            (t for t in (self._report.trials if self._report else []) if t.name == name), None
        )
        if trial is None or trial.status != "measured":
            raise TuneRefused("tune.not_measured", name=name)
        return self._deps.profiles.save_new_version(self._candidates[name].profile)

    def subscribe(self) -> asyncio.Queue[TuneReport]:
        queue: asyncio.Queue[TuneReport] = asyncio.Queue(maxsize=50)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[TuneReport]) -> None:
        self._subscribers.discard(queue)

    async def _try(self, candidate: Candidate) -> Trial:
        profile = candidate.profile
        fit = self._deps.evaluate_fit(profile)
        base = Trial(candidate.name, dict(profile.flags), fit.estimate.total_mb, "measured")
        if fit.fits is False:
            return replace(base, status="skipped_no_fit")
        try:
            snapshot = await self._deps.supervisor.start(profile)
        except StartRefused as refused:
            return replace(base, status="failed", error_code=refused.code)
        if snapshot.state is not SupervisorState.READY:
            await self._deps.supervisor.stop()
            return replace(base, status="failed", error_code=snapshot.error_code)
        try:
            reading = self._deps.gpu.read()
            run = await self._deps.lab.run(
                BenchRequest(
                    target_url=profile.base_url,
                    label=f"tune:{candidate.name}",
                    profile_id=profile.id,
                    profile_version=profile.version,
                    profile_hash=profile_hash(profile),
                    cases=(TUNE_CASE,),
                    repeats=TUNE_REPEATS,
                )
            )
        except BenchRefused as refused:
            return replace(base, status="failed", error_code=refused.code)
        finally:
            await self._deps.supervisor.stop()
        if run.status != "completed" or not run.cases:
            status: TrialStatus = "cancelled" if run.status == "cancelled" else "failed"
            return replace(base, status=status, error_code=run.error_code)
        result = run.cases[0]
        return replace(
            base,
            vram_mb=reading.vram_used_mb if reading else None,
            gen_tps=result.gen_tps,
            prompt_tps=result.prompt_tps,
            ttft_ms=result.ttft_ms,
        )

    def _update(
        self,
        base: ModelProfile,
        trials: list[Trial],
        planned: int,
        running: bool,
        recommended: str | None = None,
        drift_pct: float | None = None,
        drift_detected: bool = False,
    ) -> TuneReport:
        self._report = TuneReport(
            base.id,
            base.version,
            running,
            planned,
            list(trials),
            recommended,
            drift_pct,
            drift_detected,
        )
        for queue in self._subscribers:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(self._report)
        return self._report


def _recommend(trials: list[Trial]) -> str | None:
    baseline = next((t for t in trials if t.name == "baseline" and t.status == "measured"), None)
    if baseline is None or baseline.gen_tps is None or baseline.prompt_tps is None:
        return None
    best, best_gain = "baseline", 0.0
    for trial in trials:
        if trial is baseline or trial.gen_tps is None or trial.prompt_tps is None:
            continue
        gen = verdict(baseline.gen_tps, trial.gen_tps, higher_is_better=True)
        prompt = verdict(baseline.prompt_tps, trial.prompt_tps, higher_is_better=True)
        if "regressed" in (gen, prompt) or "improved" not in (gen, prompt):
            continue
        gain = (trial.gen_tps.median / baseline.gen_tps.median - 1) + (
            trial.prompt_tps.median / baseline.prompt_tps.median - 1
        )
        if gain > best_gain:
            best, best_gain = trial.name, gain
    return best


def _refused(trial: Trial) -> bool:
    return trial.status == "failed" and (trial.error_code or "").startswith(
        ("bench.", "server.busy", "server.port", "thermal.")
    )
