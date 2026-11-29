import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from llmperf.api.app import create_app
from tests.api.conftest import HEADERS, PORT, TOKEN


def test_api_requires_token(env):
    response = env.client.get("/api/telemetry/latest", headers={"Host": f"127.0.0.1:{PORT}"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "auth.invalid_token"


def test_api_rejects_wrong_token(env):
    headers = {**HEADERS, "X-LLMPerf-Token": "nope"}
    assert env.client.get("/api/telemetry/latest", headers=headers).status_code == 401


def test_api_rejects_bad_host(env):
    response = env.client.get("/api/telemetry/latest", headers={**HEADERS, "Host": "attacker.test"})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "security.bad_host"


def test_api_rejects_foreign_origin(env):
    response = env.client.get(
        "/api/telemetry/latest", headers={**HEADERS, "Origin": "http://evil.com"}
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "security.bad_origin"


async def test_latest_returns_sample(env):
    assert env.client.get("/api/telemetry/latest", headers=HEADERS).status_code == 204
    await env.hub.tick()
    body = env.client.get("/api/telemetry/latest", headers=HEADERS).json()
    assert body["server"]["status"] == "ready"


@pytest.mark.parametrize("seconds", [0, 901])
def test_history_rejects_out_of_range(env, seconds):
    response = env.client.get(f"/api/telemetry/history?seconds={seconds}", headers=HEADERS)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "request.invalid_seconds"


async def test_history_and_csv(env):
    await env.hub.tick()
    assert len(env.client.get("/api/telemetry/history?seconds=300", headers=HEADERS).json()) == 1
    csv_response = env.client.get("/api/telemetry/export.csv", headers=HEADERS)
    assert csv_response.headers["content-type"].startswith("text/csv")
    assert csv_response.text.startswith("t,gpu_util_pct")


def test_put_settings_persists(env):
    response = env.client.put(
        "/api/settings", headers=HEADERS, json={"lang": "en", "digits": "latn"}
    )
    assert response.status_code == 200
    saved = env.client.get("/api/settings", headers=HEADERS).json()
    assert (saved["lang"], saved["digits"], saved["stop_temp_c"]) == ("en", "latn", 80)


def test_put_settings_rejects_invalid(env):
    response = env.client.put("/api/settings", headers=HEADERS, json={"lang": "fr"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "settings.invalid"


def test_ws_closes_without_auth(env):
    with env.client.websocket_connect("/ws", headers={"Host": f"127.0.0.1:{PORT}"}) as ws:
        ws.send_json({"type": "auth", "token": "wrong"})
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_json()
    assert exc.value.code == 4401


async def test_ws_sends_latest_sample_after_auth(env):
    await env.hub.tick()
    with env.client.websocket_connect("/ws", headers={"Host": f"127.0.0.1:{PORT}"}) as ws:
        ws.send_json({"type": "auth", "token": TOKEN})
        assert ws.receive_json() == {"type": "auth.ok"}
        assert ws.receive_json()["type"] == "server.state"
        message = ws.receive_json()
    assert message["type"] == "telemetry.sample"
    assert message["data"]["server"]["status"] == "ready"


def test_ws_rejects_bad_host(env):
    with (
        pytest.raises(WebSocketDisconnect) as exc,
        env.client.websocket_connect("/ws", headers={"Host": "attacker.test"}) as ws,
    ):
        ws.receive_json()
    assert exc.value.code == 4403


def test_shutdown_callbacks_run_when_app_stops(env):
    # مراجعة M4: عميل httpx المشترك يُغلق عند إيقاف التطبيق
    closed: list[str] = []

    async def close_client() -> None:
        closed.append("http")

    app = create_app(
        env.context, TOKEN, PORT, static_dir=None, run_background=False, on_shutdown=[close_client]
    )
    with TestClient(app):
        assert closed == []
    assert closed == ["http"]


def test_responses_carry_security_headers(env):
    response = env.client.get("/api/telemetry/latest", headers=HEADERS)
    csp = response.headers["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "object-src 'none'" in csp
    assert f"ws://127.0.0.1:{PORT}" in csp
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "no-referrer"


def test_rejected_requests_also_carry_security_headers(env):
    response = env.client.get("/api/telemetry/latest", headers={"Host": "attacker.test"})
    assert response.status_code == 403
    assert response.headers["X-Content-Type-Options"] == "nosniff"
