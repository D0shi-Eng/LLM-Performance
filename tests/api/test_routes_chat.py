import json

from tests.api.conftest import HEADERS


def test_chat_streams_ndjson_events(env):
    body = {"messages": [{"role": "user", "content": "مرحبا"}]}
    response = env.client.post("/api/chat", headers=HEADERS, json=body)
    assert response.headers["content-type"].startswith("application/x-ndjson")
    events = [json.loads(line) for line in response.text.splitlines() if line]
    assert events[0]["type"] == "delta"
    assert events[-1]["type"] == "done" and events[-1]["tok_s"] == 44.6


def test_invalid_chat_is_rejected_before_streaming(env):
    response = env.client.post("/api/chat", headers=HEADERS, json={"messages": []})
    assert (response.status_code, response.json()["error"]["code"]) == (
        422,
        "chat.invalid_messages",
    )
    assert env.client.post("/api/chat", headers=HEADERS, json=[1]).status_code == 422
