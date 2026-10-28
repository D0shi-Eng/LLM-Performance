import asyncio
import io

import pytest

from llmperf.domain.telemetry import (
    HostReading,
    Ownership,
    ServerReading,
    ServerStatus,
)
from llmperf.services.telemetry_hub import TelemetryHub
from tests.domain.test_telemetry import make_sample

GPU = make_sample().gpu
HOST = HostReading(cpu_pct=5.0, cpu_per_core=(5.0,), ram_used_mb=1, ram_total_mb=2, swap_used_mb=0)


def server(status=ServerStatus.READY) -> ServerReading:
    return ServerReading(
        status=status,
        ownership=Ownership.EXTERNAL,
        base_url="http://127.0.0.1:8080",
        build=None,
        model_alias=None,
        n_ctx=None,
        slots_busy=None,
        gen_tok_s=None,
        prompt_tok_s_avg=None,
        n_tokens_max=None,
        metrics_enabled=False,
    )


class FakeGpu:
    def __init__(self, fail=False):
        self.fail = fail

    def read(self):
        if self.fail:
            raise RuntimeError("driver exploded")
        return GPU


class FakeHost:
    def read(self):
        return HOST


class FakeProbe:
    def __init__(self, statuses=None):
        self.statuses = list(statuses or [ServerStatus.READY])

    async def read(self):
        status = self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]
        return server(status)


def make_hub(clock, *, gpu=None, probe=None, capacity=900) -> TelemetryHub:
    return TelemetryHub(
        gpu or FakeGpu(), FakeHost(), probe or FakeProbe(), now=lambda: clock[0], capacity=capacity
    )


async def run_ticks(hub, clock, times):
    for t in times:
        clock[0] = float(t)
        await hub.tick()


async def test_ring_buffer_caps_at_capacity():
    clock = [0.0]
    hub = make_hub(clock, capacity=3)
    await run_ticks(hub, clock, range(5))
    history = hub.history(1e9)
    assert len(history) == 3
    assert history[0].t == 2


async def test_history_window():
    clock = [0.0]
    hub = make_hub(clock)
    await run_ticks(hub, clock, range(11))
    assert [s.t for s in hub.history(3)] == [7, 8, 9, 10]


async def test_latest_is_none_before_first_tick():
    assert make_hub([0.0]).latest() is None


async def test_gpu_exception_yields_none_gpu():
    clock = [0.0]
    sample = await make_hub(clock, gpu=FakeGpu(fail=True)).tick()
    assert sample.gpu is None
    assert sample.host == HOST


async def test_server_appears_later():
    clock = [0.0]
    hub = make_hub(clock, probe=FakeProbe([ServerStatus.DOWN, ServerStatus.READY]))
    first = await hub.tick()
    second = await hub.tick()
    assert first.server.status == ServerStatus.DOWN
    assert second.server.status == ServerStatus.READY


async def test_slow_subscriber_drops_oldest():
    clock = [0.0]
    hub = make_hub(clock)
    queue = hub.subscribe()
    await run_ticks(hub, clock, range(15))
    assert queue.qsize() == 10
    assert queue.get_nowait().t == 5


async def test_unsubscribed_queue_receives_nothing():
    clock = [0.0]
    hub = make_hub(clock)
    queue = hub.subscribe()
    hub.unsubscribe(queue)
    await hub.tick()
    assert queue.empty()


async def test_export_csv_header_and_rows():
    clock = [0.0]
    hub = make_hub(clock)
    await run_ticks(hub, clock, range(2))
    buffer = io.StringIO()
    assert hub.export_csv(buffer) == 2
    lines = buffer.getvalue().splitlines()
    assert lines[0] == (
        "t,gpu_util_pct,vram_used_mb,gpu_temp_c,power_w,bottleneck,cpu_pct,"
        "ram_used_mb,swap_used_mb,server_status,gen_tok_s"
    )
    assert len(lines) == 3


async def test_run_calls_sleep_with_interval():
    clock = [0.0]
    hub = make_hub(clock)
    calls = []

    async def fake_sleep(seconds):
        calls.append(seconds)
        if len(calls) == 3:
            raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        await hub.run(interval_s=1.0, sleep=fake_sleep)
    assert calls == [1.0, 1.0, 1.0]
    assert len(hub.history(1e9)) == 3


class FlakyProbe:
    def __init__(self):
        self.fail = False

    async def read(self):
        if self.fail:
            raise RuntimeError("probe exploded")
        return server(ServerStatus.READY)


async def test_failing_probe_marks_server_error_instead_of_stale_data():
    clock = [0.0]
    probe = FlakyProbe()
    hub = make_hub(clock, probe=probe)
    await hub.tick()
    probe.fail = True
    sample = await hub.tick()
    assert sample.server.status == ServerStatus.ERROR
    assert sample.server.gen_tok_s is None
    assert sample.server.base_url == "http://127.0.0.1:8080"
