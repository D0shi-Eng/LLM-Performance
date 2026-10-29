import httpx
import pytest

from llmperf.adapters.chat_stream import stream_chat
from llmperf.domain.chat import ChatError, StreamPart, measure, parse_messages
from llmperf.services.chat_service import ChatService

USER = [{"role": "user", "content": "مرحبا"}]


def code_of(fn):
    with pytest.raises(ChatError) as info:
        fn()
    return info.value.code


@pytest.mark.parametrize(
    "raw",
    [
        [],
        "hi",
        [{"role": "tool", "content": "x"}],
        [{"role": "user", "content": 5}],
        [{"role": "user", "content": "x" * 32_001}],
        [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}],
    ],
)
def test_invalid_conversations_are_rejected(raw):
    assert code_of(lambda: parse_messages(raw)) == "chat.invalid_messages"


def test_server_timings_win_over_remote_measurement():
    stats = measure(0.0, 0.5, 2.5, 20, {"predicted_per_second": 44.6, "predicted_n": 64})
    assert (stats.tok_s, stats.tokens, stats.ttft_ms) == (44.6, 64, 500.0)


def test_remote_measurement_excludes_first_token():
    stats = measure(0.0, 0.5, 2.5, 21, None)
    assert stats.tok_s == pytest.approx(10.0)


def test_options_are_clamped():
    service = ChatService(lambda url, payload: None, lambda: "")
    payload = service.prepare({"messages": USER, "temperature": 9, "max_tokens": 10**6})
    assert (payload["temperature"], payload["max_tokens"]) == (2.0, 8192)


async def collect(service, payload):
    return [event async for event in service.run(payload)]


async def test_stream_yields_deltas_then_stats():
    async def stream(url, payload):
        assert url == "http://srv"
        yield StreamPart("مر")
        yield StreamPart("حبا")
        yield StreamPart(timings={"predicted_per_second": 30.0, "predicted_n": 2})

    clock = iter([0.0, 0.2, 1.0])
    service = ChatService(stream, lambda: "http://srv", clock=lambda: next(clock))
    events = await collect(service, service.prepare({"messages": USER}))
    assert [e["type"] for e in events] == ["delta", "delta", "done"]
    assert events[-1]["tok_s"] == 30.0
    assert events[-1]["ttft_ms"] == pytest.approx(200.0)


async def test_server_failure_becomes_final_error_event():
    async def stream(url, payload):
        yield StreamPart("جزء")
        raise ChatError("chat.server_unreachable", reason="ConnectError")

    service = ChatService(stream, lambda: "http://srv")
    events = await collect(service, service.prepare({"messages": USER}))
    assert events[-1] == {
        "type": "error",
        "code": "chat.server_unreachable",
        "params": {"reason": "ConnectError"},
    }


async def test_adapter_parses_llama_cpp_stream():
    body = (
        'data: {"choices":[{"delta":{"role":"assistant"}}]}\n\n'
        'data: {"choices":[{"delta":{"content":"Hi"}}]}\n\n'
        "data: not-json\n\n"
        'data: {"choices":[{"delta":{}}],"timings":{"predicted_per_second":41.5}}\n\n'
        "data: [DONE]\n\n"
    )
    seen = {}

    def handler(request):
        seen["path"] = request.url.path
        seen["stream"] = b'"stream": true' in request.content or b'"stream":true' in request.content
        return httpx.Response(200, text=body)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        parts = [p async for p in stream_chat(client, "http://srv", {"messages": []})]
    assert seen == {"path": "/v1/chat/completions", "stream": True}
    assert [p.text for p in parts] == ["Hi", ""]
    assert parts[-1].timings == {"predicted_per_second": 41.5}


async def test_adapter_reports_http_errors():
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(503))
    ) as client:
        with pytest.raises(ChatError) as info:
            [p async for p in stream_chat(client, "http://srv", {})]
    assert info.value.code == "chat.server_error"
