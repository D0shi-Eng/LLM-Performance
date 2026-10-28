import json

import httpx
import pytest

from llmperf.adapters.bench_client import BenchError, CompletionClient

BASE = "http://127.0.0.1:8090"
TIMINGS = {
    "prompt_n": 4096,
    "prompt_ms": 812.5,
    "prompt_per_second": 5041.2,
    "predicted_n": 256,
    "predicted_ms": 5688.9,
    "predicted_per_second": 45.0,
}


def make_client(handler) -> CompletionClient:
    return CompletionClient(BASE, httpx.AsyncClient(transport=httpx.MockTransport(handler)))


async def test_token_ids_repeat_a_single_token_exactly():
    client = make_client(lambda request: httpx.Response(200, json={"tokens": [9707, 1]}))
    assert await client.token_ids(5) == [9707] * 5


async def test_run_sends_deterministic_request_and_reads_timings():
    sent = {}

    def handler(request):
        sent.update(json.loads(request.content))
        return httpx.Response(200, json={"content": "x", "timings": TIMINGS})

    metrics = await make_client(handler).run([9707] * 4096, n_predict=256)
    assert (metrics.ttft_ms, metrics.prompt_tps, metrics.gen_tps) == (812.5, 5041.2, 45.0)
    assert sent["n_predict"] == 256 and sent["cache_prompt"] is False
    assert sent["temperature"] == 0 and sent["seed"] == 42 and sent["ignore_eos"] is True
    assert len(sent["prompt"]) == 4096


async def test_unreachable_server_raises_bench_error():
    def refuse(request):
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(BenchError) as exc:
        await make_client(refuse).run([1], n_predict=1)
    assert exc.value.code == "bench.server_unreachable"


async def test_missing_timings_raises_bench_error():
    client = make_client(lambda request: httpx.Response(200, json={"content": "x"}))
    with pytest.raises(BenchError) as exc:
        await client.run([1], n_predict=1)
    assert exc.value.code == "bench.no_timings"
