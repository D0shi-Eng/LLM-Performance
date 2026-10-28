import time

from tests.api.conftest import HEADERS, HOST, TOKEN


def wait_for_state(env, state, timeout=3.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        body = env.client.get("/api/servers/state", headers=HEADERS).json()
        if body["state"] == state:
            return body
        time.sleep(0.02)
    raise AssertionError(f"state never became {state}: {body}")


def test_state_is_stopped_initially(env):
    body = env.client.get("/api/servers/state", headers=HEADERS).json()
    assert body["state"] == "stopped"


def test_start_refusal_returns_code_and_params(env):
    env.seed_profile()
    env.world.port_taken_by = "ollama.exe"
    response = env.client.post("/api/servers/start", headers=HEADERS, json={"id": "bonsai2-27b"})
    assert response.status_code == 409
    assert response.json()["error"] == {
        "code": "server.port_in_use",
        "params": {"port": 8090, "owner": "ollama.exe"},
    }


def test_start_unknown_profile_is_404(env):
    response = env.client.post("/api/servers/start", headers=HEADERS, json={"id": "ghost"})
    assert response.status_code == 404


def test_start_then_stop_through_api(env):
    env.seed_profile()
    with env.client:
        response = env.client.post(
            "/api/servers/start", headers=HEADERS, json={"id": "bonsai2-27b", "version": 1}
        )
        assert response.status_code == 202
        ready = wait_for_state(env, "ready")
        assert (ready["profile_id"], ready["version"]) == ("bonsai2-27b", 1)
        stopped = env.client.post("/api/servers/stop", headers=HEADERS).json()
        assert stopped["state"] == "stopped"


def test_logs_tail_and_bounds(env):
    for index in range(5):
        env.world.logs.append(f"line {index}")
    body = env.client.get("/api/logs?lines=2", headers=HEADERS).json()
    assert body == {"lines": ["line 3", "line 4"]}
    assert env.client.get("/api/logs?lines=0", headers=HEADERS).status_code == 422


def test_websocket_sends_server_state_after_auth(env):
    with env.client.websocket_connect("/ws", headers={"Host": HOST}) as ws:
        ws.send_json({"type": "auth", "token": TOKEN})
        assert ws.receive_json() == {"type": "auth.ok"}
        message = ws.receive_json()
    assert message["type"] == "server.state"
    assert message["data"]["state"] == "stopped"


def test_activity_log_source(env):
    env.activity.append("10:00:00 INFO    Port scan: 18 listening ports, 1 model servers")
    body = env.client.get("/api/logs?source=app&lines=5", headers=HEADERS).json()
    assert body["lines"][-1].endswith("1 model servers")
    assert env.client.get("/api/logs?source=disk", headers=HEADERS).status_code == 422
