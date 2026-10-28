from pathlib import Path

import httpx
import pytest

from llmperf.adapters.llama_http import LlamaHttp, parse_prometheus
from llmperf.domain.telemetry import ServerStatus

FIXTURES = Path(__file__).parent.parent / "fixtures"
BASE = "http://127.0.0.1:8080"


def make_http(handler) -> LlamaHttp:
    return LlamaHttp(BASE, httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def test_parse_prometheus_strips_prefix_and_labels():
    metrics = parse_prometheus((FIXTURES / "metrics.txt").read_text(encoding="utf-8"))
    assert metrics["tokens_predicted_total"] == 1234.0
    assert metrics["n_tokens_max"] == 6354.0
    assert not any("{" in key or key.startswith("llamacpp:") for key in metrics)


@pytest.mark.parametrize(
    ("code", "expected"),
    [(200, ServerStatus.READY), (503, ServerStatus.LOADING), (500, ServerStatus.ERROR)],
)
async def test_health_maps_status(code, expected):
    http = make_http(lambda request: httpx.Response(code))
    assert await http.health() == expected


async def test_health_connection_refused_is_down():
    def refuse(request):
        raise httpx.ConnectError("refused", request=request)

    assert await make_http(refuse).health() == ServerStatus.DOWN


async def test_metrics_501_returns_none():
    http = make_http(lambda request: httpx.Response(501))
    assert await http.metrics() is None


async def test_slots_parses_fixture():
    body = (FIXTURES / "slots.json").read_text(encoding="utf-8")
    http = make_http(lambda request: httpx.Response(200, text=body))
    slots = await http.slots()
    assert slots[1].n_decoded == 136
    assert slots[1].is_processing is True
    assert slots[1].n_ctx == 65536


async def test_only_get_requests_are_sent():
    methods = []

    def record(request):
        methods.append(request.method)
        return httpx.Response(200, json={})

    http = make_http(record)
    await http.health()
    await http.props()
    await http.metrics()
    await http.slots()
    assert set(methods) == {"GET"}


async def test_slots_parses_array_shaped_next_token():
    # شكل الرد الفعلي لنسخة b10683-d8f26eec7 على هذا الجهاز (2026-10-28)
    body = (FIXTURES / "slots_array.json").read_text(encoding="utf-8")
    http = make_http(lambda request: httpx.Response(200, text=body))
    slots = await http.slots()
    assert (slots[0].n_decoded, slots[0].is_processing) == (1173, True)


async def test_slots_malformed_payload_returns_none():
    http = make_http(lambda request: httpx.Response(200, json=[{"next_token": "weird"}]))
    assert await http.slots() is None
