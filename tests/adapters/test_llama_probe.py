import httpx

from llmperf.adapters.llama_http import LlamaHttp
from llmperf.adapters.llama_probe import LlamaServerProbe
from llmperf.domain.rate import GenerationRateTracker
from llmperf.domain.telemetry import Ownership, ServerStatus

BASE = "http://127.0.0.1:8080"


class FakeServer:
    """خادم وهمي قابل للبرمجة يسجّل عدد طلبات كل مسار."""

    def __init__(self):
        self.health_code = 200
        self.metrics_code = 501
        self.n_decoded = 0
        self.idle = False
        self.calls: dict[str, int] = {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.calls[path] = self.calls.get(path, 0) + 1
        if path == "/health":
            if self.health_code is None:
                raise httpx.ConnectError("refused", request=request)
            return httpx.Response(self.health_code)
        if path == "/props":
            return httpx.Response(
                200, json={"build_info": "b10683-d8f26eec7", "model_alias": "bonsai-2-27b"}
            )
        if path == "/slots":
            return httpx.Response(
                200,
                json=[
                    {
                        "id": 0,
                        "id_task": 1,
                        "n_ctx": 16384,
                        "is_processing": not self.idle,
                        "next_token": {"n_decoded": self.n_decoded},
                    }
                ],
            )
        if path == "/metrics":
            return httpx.Response(self.metrics_code, text="llamacpp:n_tokens_max 900\n")
        return httpx.Response(404)


def make_probe(server: FakeServer, clock: list[float]) -> LlamaServerProbe:
    http = LlamaHttp(BASE, httpx.AsyncClient(transport=httpx.MockTransport(server)))
    return LlamaServerProbe(
        http, BASE, Ownership.EXTERNAL, GenerationRateTracker(), now=lambda: clock[0]
    )


async def test_probe_down_has_no_optional_fields():
    server = FakeServer()
    server.health_code = None
    reading = await make_probe(server, [0.0]).read()
    assert reading.status == ServerStatus.DOWN
    assert reading.ownership == Ownership.EXTERNAL
    assert reading.build is None and reading.gen_tok_s is None and reading.n_ctx is None


async def test_probe_ready_without_metrics():
    server, clock = FakeServer(), [0.0]
    probe = make_probe(server, clock)
    server.n_decoded = 100
    await probe.read()
    clock[0], server.n_decoded = 2.0, 180
    reading = await probe.read()
    assert reading.status == ServerStatus.READY
    assert reading.metrics_enabled is False
    assert reading.gen_tok_s == 40.0
    assert reading.n_ctx == 16384 and reading.slots_busy == 1
    assert reading.build == "b10683-d8f26eec7" and reading.model_alias == "bonsai-2-27b"


async def test_probe_reads_metrics_when_enabled():
    server = FakeServer()
    server.metrics_code = 200
    reading = await make_probe(server, [0.0]).read()
    assert reading.metrics_enabled is True
    assert reading.n_tokens_max == 900


async def test_probe_caches_props_until_restart():
    server = FakeServer()
    probe = make_probe(server, [0.0])
    await probe.read()
    await probe.read()
    assert server.calls["/props"] == 1
    server.health_code = None
    await probe.read()
    server.health_code = 200
    await probe.read()
    assert server.calls["/props"] == 2


async def test_probe_reports_last_request_rate_when_idle():
    server, clock = FakeServer(), [0.0]
    probe = make_probe(server, clock)
    server.n_decoded = 0
    await probe.read()
    clock[0], server.n_decoded = 1.0, 44
    await probe.read()
    clock[0] = 2.0
    server.idle = True
    reading = await probe.read()
    assert reading.slots_busy == 0
    assert reading.last_gen_tok_s == 44.0
