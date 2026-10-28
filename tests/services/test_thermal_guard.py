from dataclasses import replace

from llmperf.domain.thermal import ThermalEvent
from llmperf.services.thermal_guard import ThermalGuard
from tests.domain.test_telemetry import make_sample


class FakeSupervisor:
    def __init__(self, owned=True):
        self.owned = owned
        self.stopped = 0

    def owned_pid(self):
        return 4242 if self.owned else None

    async def stop(self):
        self.stopped += 1


class FakeNotifier:
    def __init__(self):
        self.sent = []

    def notify(self, key, **params):
        self.sent.append((key, params))


def hot(temp):
    sample = make_sample()
    return replace(sample, gpu=replace(sample.gpu, temp_c=temp))


def make_guard(supervisor, thresholds=(75, 80)):
    notifier, cancelled = FakeNotifier(), []

    async def cancel_jobs():
        cancelled.append(True)

    guard = ThermalGuard(lambda: thresholds, supervisor, notifier, cancel_jobs)
    return guard, notifier, cancelled


async def test_stop_cancels_jobs_and_stops_owned_server():
    supervisor = FakeSupervisor(owned=True)
    guard, notifier, cancelled = make_guard(supervisor)
    for _ in range(5):
        await guard.on_sample(hot(82))
    assert cancelled == [True]
    assert supervisor.stopped == 1
    assert notifier.sent[-1] == ("thermal.stop", {"temp_c": 82})


async def test_stop_with_external_server_only_notifies():
    supervisor = FakeSupervisor(owned=False)
    guard, notifier, _ = make_guard(supervisor)
    for _ in range(5):
        await guard.on_sample(hot(82))
    assert supervisor.stopped == 0
    assert notifier.sent[-1][0] == "thermal.stop"


async def test_sensor_loss_alerts_without_stopping():
    supervisor = FakeSupervisor(owned=True)
    guard, notifier, _ = make_guard(supervisor)
    await guard.on_sample(hot(60))
    await guard.on_sample(make_sample(gpu=None))
    assert supervisor.stopped == 0
    assert notifier.sent == [("thermal.sensor_lost", {})]


async def test_alerts_are_published_to_subscribers():
    guard, _, _ = make_guard(FakeSupervisor())
    queue = guard.subscribe()
    for _ in range(5):
        await guard.on_sample(hot(76))
    alert = queue.get_nowait()
    assert (alert.event, alert.temp_c) == (ThermalEvent.WARN, 76)


async def test_threshold_change_takes_effect():
    thresholds = [(75, 80)]
    supervisor = FakeSupervisor()
    notifier = FakeNotifier()

    async def cancel_jobs():
        pass

    guard = ThermalGuard(lambda: thresholds[0], supervisor, notifier, cancel_jobs)
    thresholds[0] = (65, 70)
    for _ in range(5):
        await guard.on_sample(hot(72))
    assert supervisor.stopped == 1


async def test_guard_keeps_running_when_stopping_fails():
    # مراجعة I5: استثناء أثناء الإيقاف لا يُنهي مراقبة الحرارة
    import asyncio

    class BrokenSupervisor(FakeSupervisor):
        async def stop(self):
            raise TimeoutError("process refused to die")

    guard, *_ = make_guard(BrokenSupervisor(owned=True))
    queue: asyncio.Queue = asyncio.Queue()
    for _ in range(6):
        queue.put_nowait(hot(82))
    task = asyncio.create_task(guard.run(queue))
    for _ in range(20):
        await asyncio.sleep(0)
    assert not task.done()
    task.cancel()


async def test_start_blocked_until_temperature_recovers():
    guard, _, _ = make_guard(FakeSupervisor(owned=False))
    assert guard.allows_start() is True
    for _ in range(5):
        await guard.on_sample(hot(76))
    assert guard.allows_start() is False
