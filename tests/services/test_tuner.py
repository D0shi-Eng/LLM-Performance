from dataclasses import replace

import pytest

from llmperf.domain.bench import BenchRun, CaseResult, IterationMetrics
from llmperf.domain.profile import parse_command
from llmperf.domain.vram import VramEstimate
from llmperf.services.fit_service import ProfileFit
from llmperf.services.server_supervisor import StartRefused, SupervisorSnapshot, SupervisorState
from llmperf.services.tuner import Tuner, TunerDeps, TuneRefused
from tests.domain.test_bench import FP
from tests.domain.test_telemetry import make_sample

BASE = parse_command(
    ["s.exe", "-m", "m.gguf", "-c", "16384", "--cache-type-k", "q4_0", "--cache-type-v", "q4_0"],
    "bonsai2-27b",
)
BASE = replace(BASE, version=3)

# سرعات وهمية حسب المرشح: ub-2048 يسرّع معالجة الطلب كثيرًا
SPEEDS = {
    "baseline": (45.0, 880.0),
    "ub-1024": (45.1, 1500.0),
    "ub-2048": (45.0, 2100.0),
    "kv-q8_0": (45.2, 879.0),
    "ctx-32768": (44.9, 875.0),
}


def trial_name(profile):
    flags = profile.flags
    if flags.get("-ub") == 2048:
        return "ub-2048"
    if flags.get("-ub") == 1024:
        return "ub-1024"
    if flags.get("--cache-type-k") == "q8_0":
        return "kv-q8_0"
    if flags.get("-c") == 32768:
        return "ctx-32768"
    return "baseline"


class FakeSupervisor:
    def __init__(self, refuse=None, crash_on=None):
        self.refuse = refuse
        self.crash_on = crash_on
        self.started = []
        self.stops = 0

    def preflight(self, profile):
        if self.refuse:
            raise StartRefused(self.refuse)

    async def start(self, profile):
        self.started.append(trial_name(profile))
        if trial_name(profile) == self.crash_on:
            return SupervisorSnapshot(SupervisorState.ERROR, error_code="vram.out_of_memory")
        return SupervisorSnapshot(SupervisorState.READY, profile_id=profile.id, pid=1)

    async def stop(self):
        self.stops += 1


class FakeLab:
    def __init__(self, supervisor, cancel_on=None):
        self.supervisor = supervisor
        self.cancel_on = cancel_on
        self.cancelled = False

    async def run(self, request):
        name = self.supervisor.started[-1]
        gen, prompt = SPEEDS[name]
        status = "cancelled" if name == self.cancel_on else "completed"
        iterations = [IterationMetrics(4000.0, prompt + d, gen + d / 10) for d in (-1, 0, 1)]
        return BenchRun(
            None,
            0.0,
            name,
            request.target_url,
            "bonsai2-27b",
            3,
            FP,
            [CaseResult.from_iterations(request.cases[0], iterations)],
            [],
            40,
            60,
            [],
            status,
        )

    def cancel(self):
        self.cancelled = True


def fit_for(fits_names):
    def evaluate(profile):
        estimate = VramEstimate(6873, 0, 288, 512, 7673)
        return ProfileFit(estimate, 16311, 15000, trial_name(profile) in fits_names)

    return evaluate


class MemoryProfiles:
    def __init__(self):
        self.saved = []

    def save_new_version(self, profile):
        saved = replace(profile, version=4)
        self.saved.append(saved)
        return saved


def make_tuner(supervisor=None, lab=None, fits=tuple(SPEEDS)):
    supervisor = supervisor or FakeSupervisor()
    lab = lab or FakeLab(supervisor)
    profiles = MemoryProfiles()
    gpu = type("G", (), {"read": lambda self: make_sample().gpu})()
    tuner = Tuner(
        TunerDeps(
            supervisor=supervisor, lab=lab, evaluate_fit=fit_for(fits), gpu=gpu, profiles=profiles
        )
    )
    return tuner, supervisor, lab, profiles


async def test_measures_each_candidate_and_recommends_real_gain():
    tuner, supervisor, _, _ = make_tuner()
    report = await tuner.run(BASE, max_trials=5)
    assert [t.name for t in report.trials] == list(SPEEDS)
    assert all(t.status == "measured" for t in report.trials)
    assert supervisor.stops == 6  # خمسة مرشحين + إعادة قياس خط الأساس
    assert report.recommended == "ub-2048"
    assert report.trials[0].vram_mb == 7400


async def test_no_meaningful_gain_recommends_baseline():
    global SPEEDS
    original = SPEEDS
    SPEEDS = {name: (45.0, 880.0) for name in original}
    try:
        tuner, *_ = make_tuner()
        report = await tuner.run(BASE, max_trials=5)
        assert report.recommended == "baseline"
    finally:
        SPEEDS = original


async def test_candidate_that_does_not_fit_is_skipped_without_starting():
    tuner, supervisor, _, _ = make_tuner(fits=("baseline", "ub-1024", "kv-q8_0", "ctx-32768"))
    report = await tuner.run(BASE, max_trials=5)
    skipped = {t.name: t.status for t in report.trials}["ub-2048"]
    assert skipped == "skipped_no_fit"
    assert "ub-2048" not in supervisor.started


async def test_crash_marks_trial_failed_and_continues():
    tuner, *_ = make_tuner(supervisor=FakeSupervisor(crash_on="ub-1024"))
    report = await tuner.run(BASE, max_trials=3)
    failed = report.trials[1]
    assert (failed.status, failed.error_code) == ("failed", "vram.out_of_memory")
    assert report.trials[2].status == "measured"


async def test_cancelled_benchmark_stops_tuning():
    supervisor = FakeSupervisor()
    tuner, *_ = make_tuner(supervisor=supervisor, lab=FakeLab(supervisor, cancel_on="ub-1024"))
    report = await tuner.run(BASE, max_trials=5)
    assert [t.status for t in report.trials] == ["measured", "cancelled"]
    assert report.recommended is None


async def test_refusal_before_first_trial_raises():
    tuner, *_ = make_tuner(supervisor=FakeSupervisor(refuse="server.busy_external"))
    with pytest.raises(TuneRefused) as exc:
        await tuner.run(BASE)
    assert exc.value.code == "server.busy_external"


async def test_apply_saves_new_version_of_recommended_candidate():
    tuner, _, _, profiles = make_tuner()
    await tuner.run(BASE, max_trials=5)
    saved = tuner.apply("ub-2048")
    assert saved.version == 4
    assert saved.flags["-ub"] == 2048 and saved.flags["-b"] == 2048
    assert profiles.saved[0].id == "bonsai2-27b"


async def test_apply_unmeasured_candidate_is_refused():
    tuner, *_ = make_tuner(fits=("baseline",))
    await tuner.run(BASE, max_trials=2)
    with pytest.raises(TuneRefused) as exc:
        tuner.apply("ub-1024")
    assert exc.value.code == "tune.not_measured"


class DriftingLab(FakeLab):
    """خط الأساس يُقاس أبطأ في المرة الثانية، كما يحدث حين يسخن الكرت أثناء الضبط."""

    def __init__(self, supervisor, second_baseline_gen):
        super().__init__(supervisor)
        self.second_baseline_gen = second_baseline_gen
        self.baseline_runs = 0

    async def run(self, request):
        run = await super().run(request)
        if self.supervisor.started[-1] == "baseline":
            self.baseline_runs += 1
            if self.baseline_runs == 2:
                gen = self.second_baseline_gen
                iterations = [IterationMetrics(4000.0, 880.0 + d, gen + d / 10) for d in (-1, 0, 1)]
                run = replace(run, cases=[CaseResult.from_iterations(request.cases[0], iterations)])
        return run


async def test_baseline_is_rechecked_at_the_end():
    supervisor = FakeSupervisor()
    tuner, *_ = make_tuner(supervisor=supervisor, lab=DriftingLab(supervisor, 45.0))
    report = await tuner.run(BASE, max_trials=3)
    assert supervisor.started == ["baseline", "ub-1024", "ub-2048", "baseline"]
    assert report.drift_pct is not None and abs(report.drift_pct) < 2
    assert report.recommended == "ub-2048"


async def test_drift_blocks_recommendation():
    supervisor = FakeSupervisor()
    tuner, *_ = make_tuner(supervisor=supervisor, lab=DriftingLab(supervisor, 41.0))
    report = await tuner.run(BASE, max_trials=3)
    assert report.drift_pct is not None and report.drift_pct < -2
    assert report.recommended is None
    assert report.drift_detected is True


async def test_bench_refusal_mid_tuning_ends_with_failed_trial_not_stuck():
    # مراجعة I1: الكرت لم يبرد بين التجارب ← bench.gpu_hot
    from llmperf.services.bench_lab import BenchRefused

    supervisor = FakeSupervisor()

    class HotLab(FakeLab):
        async def run(self, request):
            if supervisor.started[-1] == "ub-1024":
                raise BenchRefused("bench.gpu_hot", temp_c=55, limit_c=50)
            return await super().run(request)

    tuner, *_ = make_tuner(supervisor=supervisor, lab=HotLab(supervisor))
    report = await tuner.run(BASE, max_trials=3)
    assert report.running is False
    assert report.trials[1].status == "failed"
    assert report.trials[1].error_code == "bench.gpu_hot"
    assert supervisor.stops >= 2
    assert tuner.running is False


async def test_start_refusal_mid_tuning_releases_the_tuner():
    supervisor = FakeSupervisor()
    original = supervisor.start

    async def refuse_second(profile):
        if supervisor.started:
            raise StartRefused("server.busy_external")
        return await original(profile)

    supervisor.start = refuse_second
    tuner, *_ = make_tuner(supervisor=supervisor)
    report = await tuner.run(BASE, max_trials=3)
    assert report.running is False
    assert report.trials[-1].error_code == "server.busy_external"
