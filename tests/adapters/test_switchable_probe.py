from llmperf.adapters.switchable_probe import SwitchableServerProbe
from llmperf.domain.telemetry import Ownership
from tests.services.test_telemetry_hub import server


class RecordingProbe:
    def __init__(self, url, ownership):
        self.url, self.ownership = url, ownership

    async def read(self):
        reading = server()
        return type(reading)(
            **{**reading.__dict__, "base_url": self.url, "ownership": self.ownership}
        )


def make_probe():
    return SwitchableServerProbe(RecordingProbe, "http://127.0.0.1:8080")


async def test_defaults_to_external_server():
    reading = await make_probe().read()
    assert (reading.base_url, reading.ownership) == ("http://127.0.0.1:8080", Ownership.EXTERNAL)


async def test_target_switches_url_and_ownership():
    probe = make_probe()
    probe.target("http://127.0.0.1:8090", Ownership.OWNED)
    reading = await probe.read()
    assert (reading.base_url, reading.ownership) == ("http://127.0.0.1:8090", Ownership.OWNED)


async def test_reset_returns_to_external():
    probe = make_probe()
    probe.target("http://127.0.0.1:8090", Ownership.OWNED)
    probe.reset()
    assert (await probe.read()).ownership == Ownership.EXTERNAL


async def test_set_default_switches_external_target():
    probe = make_probe()
    probe.set_default("http://127.0.0.1:9090")
    assert probe.default_url == "http://127.0.0.1:9090"
    assert (await probe.read()).base_url == "http://127.0.0.1:9090"


async def test_set_default_does_not_interrupt_owned_server():
    probe = make_probe()
    probe.target("http://127.0.0.1:8090", Ownership.OWNED)
    probe.set_default("http://127.0.0.1:9090")
    assert (await probe.read()).base_url == "http://127.0.0.1:8090"
    probe.reset()
    assert (await probe.read()).base_url == "http://127.0.0.1:9090"
