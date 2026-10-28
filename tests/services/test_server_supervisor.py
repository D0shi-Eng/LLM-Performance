import asyncio
from dataclasses import replace
from pathlib import Path

import pytest

from llmperf.domain.profile import ModelProfile
from llmperf.domain.telemetry import Ownership, ServerStatus
from llmperf.services.log_buffer import LogBuffer
from llmperf.services.server_supervisor import (
    FitResult,
    ServerSupervisor,
    StartRefused,
    SupervisorDeps,
    SupervisorState,
)

PROFILE = ModelProfile(
    id="bonsai2-27b",
    version=2,
    binary=Path("llama-server.exe"),
    model=Path("m.gguf"),
    mmproj=None,
    host="127.0.0.1",
    port=8090,
    load_timeout_s=10,
    flags={"-c": 16384},
)


class FakeProcess:
    def __init__(self, pid=4242):
        self.pid = pid
        self.exit_code = None
        self.terminated = False

    def poll(self):
        return self.exit_code

    def terminate_and_wait(self, timeout_s):
        self.terminated = True
        self.exit_code = 1
        return 1


class FakeLauncher:
    def __init__(self):
        self.process = FakeProcess()
        self.argv = None
        self.sink = None

    def launch(self, argv, log_sink):
        self.argv, self.sink = argv, log_sink
        if self.process.exit_code is not None:
            # العملية السابقة انتهت؛ تشغيل جديد يعني عملية جديدة كما في الواقع
            self.process = FakeProcess(pid=self.process.pid + 1)
        return self.process


class FakeProbe:
    def __init__(self):
        self.targets = []

    def target(self, url, ownership):
        self.targets.append((url, ownership))

    def reset(self):
        self.targets.append(("reset", None))


class World:
    """كل تبعيات المشرف قابلة للبرمجة من الاختبار."""

    def __init__(self):
        self.clock = 0.0
        self.launcher = FakeLauncher()
        self.probe = FakeProbe()
        self.logs = LogBuffer()
        self.external = []
        self.port_taken_by = None
        self.health_sequence = [ServerStatus.LOADING, ServerStatus.READY]
        self.fit = FitResult(fits=True, need_mb=7673, free_mb=14000)
        self.sensor = True
        self.allow_without_sensor = False
        self.on_sleep = None

    async def health(self, url):
        if len(self.health_sequence) > 1:
            return self.health_sequence.pop(0)
        return self.health_sequence[0]

    async def sleep(self, seconds):
        self.clock += seconds
        if self.on_sleep:
            self.on_sleep()
        await asyncio.sleep(0)

    def supervisor(self):
        return ServerSupervisor(
            SupervisorDeps(
                launcher=self.launcher,
                find_external=lambda exclude: list(self.external),
                port_owner=lambda port: self.port_taken_by,
                health=self.health,
                probe=self.probe,
                logs=self.logs,
                fit_check=lambda profile: self.fit,
                sensor_ok=lambda: self.sensor,
                allow_without_sensor=lambda: self.allow_without_sensor,
                sleep=self.sleep,
                now=lambda: self.clock,
            )
        )


@pytest.fixture
def world():
    return World()


async def refused_code(supervisor, profile=PROFILE):
    with pytest.raises(StartRefused) as exc:
        await supervisor.start(profile)
    return exc.value


async def test_start_reaches_ready_and_targets_probe(world):
    supervisor = world.supervisor()
    snapshot = await supervisor.start(PROFILE)
    assert snapshot.state == SupervisorState.READY
    assert (snapshot.profile_id, snapshot.version, snapshot.pid) == ("bonsai2-27b", 2, 4242)
    assert world.probe.targets[-1] == ("http://127.0.0.1:8090", Ownership.OWNED)
    assert world.launcher.argv[:3] == ["llama-server.exe", "-m", "m.gguf"]
    await supervisor.stop()


async def test_start_refused_when_external_running(world):
    world.external = [object()]
    error = await refused_code(world.supervisor())
    assert error.code == "server.busy_external"
    assert world.launcher.argv is None


async def test_second_start_refused_while_running(world):
    supervisor = world.supervisor()
    await supervisor.start(PROFILE)
    assert (await refused_code(supervisor)).code == "server.already_running"
    await supervisor.stop()


async def test_port_in_use_names_owner(world):
    world.port_taken_by = "ollama.exe"
    error = await refused_code(world.supervisor())
    assert (error.code, error.params) == (
        "server.port_in_use",
        {"port": 8090, "owner": "ollama.exe"},
    )


async def test_vram_refusal_carries_numbers(world):
    world.fit = FitResult(fits=False, need_mb=18000, free_mb=14000)
    error = await refused_code(world.supervisor())
    assert (error.code, error.params) == ("vram.insufficient", {"need_mb": 18000, "free_mb": 14000})


async def test_sensor_missing_blocks_unless_override(world):
    world.sensor = False
    assert (await refused_code(world.supervisor())).code == "thermal.sensor_unavailable"
    world.allow_without_sensor = True
    supervisor = world.supervisor()
    assert (await supervisor.start(PROFILE)).state == SupervisorState.READY
    await supervisor.stop()


async def test_crash_during_loading_releases_lock(world):
    world.health_sequence = [ServerStatus.LOADING]

    def crash():
        world.launcher.sink("error: failed to load model")
        world.launcher.process.exit_code = 1

    world.on_sleep = crash
    supervisor = world.supervisor()
    snapshot = await supervisor.start(PROFILE)
    assert snapshot.state == SupervisorState.ERROR
    assert snapshot.error_code == "server.crashed"
    assert "error: failed to load model" in snapshot.log_tail
    assert world.probe.targets[-1] == ("reset", None)
    world.on_sleep = None
    world.health_sequence = [ServerStatus.READY]
    world.launcher.process = FakeProcess(pid=5000)
    assert (await supervisor.start(PROFILE)).state == SupervisorState.READY
    await supervisor.stop()


async def test_oom_in_log_maps_to_vram_code(world):
    world.health_sequence = [ServerStatus.LOADING]

    def oom():
        world.launcher.sink("ggml_cuda: cudaMalloc failed: out of memory")
        world.launcher.process.exit_code = 1

    world.on_sleep = oom
    snapshot = await world.supervisor().start(PROFILE)
    assert snapshot.error_code == "vram.out_of_memory"


async def test_load_timeout_terminates(world):
    world.health_sequence = [ServerStatus.LOADING]
    snapshot = await world.supervisor().start(PROFILE)
    assert snapshot.state == SupervisorState.ERROR
    assert snapshot.error_code == "server.load_timeout"
    assert world.launcher.process.terminated


async def test_stop_returns_to_external_probe(world):
    supervisor = world.supervisor()
    await supervisor.start(PROFILE)
    snapshot = await supervisor.stop()
    assert snapshot.state == SupervisorState.STOPPED
    assert world.launcher.process.terminated
    assert world.probe.targets[-1] == ("reset", None)


async def test_crash_after_ready_detected_by_watcher(world):
    supervisor = world.supervisor()
    await supervisor.start(PROFILE)
    world.launcher.process.exit_code = 3
    for _ in range(5):
        await asyncio.sleep(0)
    assert supervisor.snapshot().state == SupervisorState.ERROR
    assert supervisor.snapshot().error_code == "server.crashed"


async def test_subscribers_see_state_changes(world):
    supervisor = world.supervisor()
    queue = supervisor.subscribe()
    await supervisor.start(PROFILE)
    states = [queue.get_nowait().state for _ in range(queue.qsize())]
    assert states == [SupervisorState.STARTING, SupervisorState.LOADING, SupervisorState.READY]
    await supervisor.stop()


async def test_stop_when_idle_is_harmless(world):
    assert (await world.supervisor().stop()).state == SupervisorState.STOPPED


async def test_lifecycle_is_logged_for_the_activity_view(world, caplog):
    import logging

    caplog.set_level(logging.INFO, logger="llmperf")
    supervisor = world.supervisor()
    await supervisor.start(PROFILE)
    await supervisor.stop()
    text = caplog.text
    assert "bonsai2-27b" in text and "ready" in text.lower() and "stopped" in text.lower()


async def test_launch_failure_does_not_lock_the_supervisor(world):
    # مراجعة C1: مسار ملف الخادم خاطئ ← Popen يرفع استثناء بعد STARTING
    def broken(argv, sink):
        raise FileNotFoundError("llama-server.exe")

    world.launcher.launch = broken
    supervisor = world.supervisor()
    snapshot = await supervisor.start(PROFILE)
    assert snapshot.state == SupervisorState.ERROR
    assert snapshot.error_code == "server.launch_failed"
    world.launcher.launch = FakeLauncher().launch
    world.launcher = FakeLauncher()
    assert (await world.supervisor().start(PROFILE)).state == SupervisorState.READY


async def test_launch_failure_on_same_supervisor_allows_retry(world):
    original = world.launcher.launch
    calls = []

    def flaky(argv, sink):
        calls.append(1)
        if len(calls) == 1:
            raise OSError("assign to job failed")
        return original(argv, sink)

    world.launcher.launch = flaky
    supervisor = world.supervisor()
    assert (await supervisor.start(PROFILE)).state == SupervisorState.ERROR
    assert (await supervisor.start(PROFILE)).state == SupervisorState.READY
    await supervisor.stop()


async def test_stop_aborts_a_model_that_is_still_loading(world):
    # مراجعة I3: الإيقاف أثناء التحميل لا ينتظر مهلة التحميل كاملة
    world.health_sequence = [ServerStatus.LOADING]
    supervisor = world.supervisor()
    start = asyncio.create_task(supervisor.start(PROFILE))
    for _ in range(5):
        await asyncio.sleep(0)
    stopped = await asyncio.wait_for(supervisor.stop(), timeout=1)
    assert stopped.state == SupervisorState.STOPPED
    assert world.launcher.process.terminated
    result = await asyncio.wait_for(start, timeout=1)
    assert result.state == SupervisorState.STOPPED


async def test_stop_that_raises_still_releases_the_supervisor(world):
    # مراجعة I5: فشل الإنهاء لا يترك الحالة عالقة في STOPPING
    supervisor = world.supervisor()
    await supervisor.start(PROFILE)

    def explode(timeout_s):
        raise TimeoutError("still alive")

    world.launcher.process.terminate_and_wait = explode
    snapshot = await supervisor.stop()
    assert snapshot.state == SupervisorState.ERROR
    assert snapshot.error_code == "server.stop_failed"
    world.launcher.process = FakeProcess(pid=9000)
    assert (await supervisor.start(PROFILE)).state == SupervisorState.READY


async def test_start_refused_while_gpu_is_still_hot(world):
    supervisor = world.supervisor()
    supervisor._deps = replace(supervisor._deps, thermal_ok=lambda: False)
    error = await refused_code(supervisor)
    assert error.code == "thermal.not_recovered"
