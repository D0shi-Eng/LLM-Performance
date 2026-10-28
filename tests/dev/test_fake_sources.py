from llmperf.dev.fake_sources import FakeGpuSource, FakeHostSource, FakeServerProbe
from llmperf.domain.telemetry import ServerStatus, ThrottleReason


def test_fake_sources_deterministic():
    clock = [2.0]
    gpu = FakeGpuSource(now=lambda: clock[0])
    first, second = gpu.read(), gpu.read()
    assert first == second
    assert ThrottleReason.SW_POWER_CAP in first.throttle
    assert 40 <= first.temp_c <= 46
    clock[0] = 3.0
    assert ThrottleReason.SW_POWER_CAP not in gpu.read().throttle


def test_fake_host_reading():
    assert FakeHostSource().read().ram_total_mb == 32452


async def test_fake_server_is_ready_external():
    reading = await FakeServerProbe(now=lambda: 4.0).read()
    assert reading.status == ServerStatus.READY
    assert reading.build == "b10683-d8f26eec7"
    assert reading.metrics_enabled is False
    assert reading.gen_tok_s and reading.gen_tok_s > 0
