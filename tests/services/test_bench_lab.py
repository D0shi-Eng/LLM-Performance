import asyncio
from dataclasses import replace

import pytest

from llmperf.adapters.bench_client import BenchError
from llmperf.domain.bench import BenchCase, EnvFingerprint, IterationMetrics
from llmperf.services.bench_lab import (
    BenchLab,
    BenchLabDeps,
    BenchRefused,
    BenchRequest,
    ServerInfo,
)
from tests.domain.test_telemetry import make_sample

FP = EnvFingerprint("RTX", "617.42", "b10683", "h", "4800", "381b")
GPU = make_sample(throttle=0x4).gpu


class FakeClient:
    def __init__(self, fail_at=None):
        self.calls = 0
        self.fail_at = fail_at
        self.on_run = None

    async def token_ids(self, count):
        return [1] * count

    async def run(self, prompt_ids, n_predict):
        self.calls += 1
        if self.on_run:
            self.on_run(self.calls)
        if self.fail_at == self.calls:
            raise BenchError("bench.server_unreachable")
        return IterationMetrics(
            ttft_ms=800.0 + self.calls, prompt_tps=5000.0, gen_tps=40.0 + self.calls
        )


class FakeGpu:
    def __init__(self, temps):
        self.temps = list(temps)

    def read(self):
        temp = self.temps.pop(0) if len(self.temps) > 1 else self.temps[0]
        return replace(GPU, temp_c=temp)


class MemoryStore:
    def __init__(self):
        self.saved = []

    def save(self, run):
        self.saved.append(run)
        return len(self.saved)


class World:
    def __init__(self, info=None, temps=(40,), client=None):
        self.client = client or FakeClient()
        self.info = info or ServerInfo(ready=True, n_ctx=16384, busy=0, build="b10683")
        self.gpu = FakeGpu(temps)
        self.store = MemoryStore()
        self.clock = 0.0

    async def server_info(self, url):
        return self.info

    async def sleep(self, seconds):
        self.clock += seconds
        await asyncio.sleep(0)

    def lab(self):
        return BenchLab(
            BenchLabDeps(
                client_factory=lambda url: self.client,
                server_info=self.server_info,
                gpu=self.gpu,
                fingerprint=lambda build, profile_hash: FP,
                store=self.store,
                sleep=self.sleep,
                now=lambda: self.clock,
            )
        )


def request(**overrides):
    base = dict(
        target_url="http://127.0.0.1:8090",
        label="q4",
        profile_id="bonsai2-27b",
        profile_version=1,
        profile_hash="h",
        cases=(BenchCase(512, 64), BenchCase(4096, 64), BenchCase(16384, 256)),
        repeats=3,
        warmup=1,
    )
    return BenchRequest(**{**base, **overrides})


async def test_run_measures_cases_and_discards_warmup():
    world = World()
    run = await world.lab().run(request())
    assert run.status == "completed"
    assert world.client.calls == 2 * (1 + 3)
    assert [c.case for c in run.cases] == [BenchCase(512, 64), BenchCase(4096, 64)]
    assert [len(c.iterations) for c in run.cases] == [3, 3]
    assert run.cases[0].gen_tps.median == 43.0  # التكرارات 2..4 بعد إهمال التسخين
    assert run.skipped == [BenchCase(16384, 256)]
    assert run.throttle_seen == ["sw_power_cap"]
    assert run.id == 1 and world.store.saved[0].fingerprint == FP


async def test_refuses_when_server_not_ready():
    world = World(info=ServerInfo(ready=False, n_ctx=None, busy=0, build=""))
    with pytest.raises(BenchRefused) as exc:
        await world.lab().run(request())
    assert exc.value.code == "bench.server_not_ready"


async def test_refuses_when_server_busy_with_other_requests():
    world = World(info=ServerInfo(ready=True, n_ctx=16384, busy=1, build="b"))
    with pytest.raises(BenchRefused) as exc:
        await world.lab().run(request())
    assert exc.value.code == "bench.server_busy"


async def test_waits_for_gpu_to_cool_then_runs():
    world = World(temps=[62, 55, 48, 40])
    run = await world.lab().run(request())
    assert run.status == "completed"
    assert run.temp_start_c == 48


async def test_refuses_when_gpu_stays_hot():
    world = World(temps=[70])
    with pytest.raises(BenchRefused) as exc:
        await world.lab().run(request())
    assert exc.value.code == "bench.gpu_hot"
    assert world.clock >= 120


async def test_cancel_stops_and_saves_partial_run():
    world = World()
    lab = world.lab()
    world.client.on_run = lambda calls: lab.cancel() if calls == 2 else None
    run = await lab.run(request())
    assert run.status == "cancelled"
    assert world.client.calls == 2
    assert world.store.saved[0].status == "cancelled"


async def test_server_error_marks_run_failed():
    world = World(client=FakeClient(fail_at=3))
    run = await world.lab().run(request())
    assert (run.status, run.error_code) == ("failed", "bench.server_unreachable")


async def test_second_run_while_busy_is_refused():
    world = World()
    lab = world.lab()
    gate = asyncio.Event()

    async def slow_info(url):
        await gate.wait()
        return world.info

    lab._deps = replace(lab._deps, server_info=slow_info)
    first = asyncio.create_task(lab.run(request()))
    await asyncio.sleep(0)
    with pytest.raises(BenchRefused) as exc:
        await lab.run(request())
    assert exc.value.code == "bench.busy"
    gate.set()
    await first


async def test_progress_events_reach_subscribers():
    world = World()
    lab = world.lab()
    queue = lab.subscribe()
    await lab.run(request(cases=(BenchCase(512, 64),), repeats=2, warmup=1))
    phases = [queue.get_nowait().phase for _ in range(queue.qsize())]
    assert phases[0] == "preparing" and phases[-1] == "completed"
    assert "warmup" in phases and phases.count("measuring") == 2


async def test_late_refusal_publishes_failed_phase():
    # مراجعة I2: الرفض بعد "preparing" يجب أن يُنهي حالة الواجهة
    world = World(temps=[70])
    lab = world.lab()
    queue = lab.subscribe()
    with pytest.raises(BenchRefused):
        await lab.run(request())
    phases = [queue.get_nowait().phase for _ in range(queue.qsize())]
    assert phases[0] == "preparing"
    assert phases[-1] == "failed"
