from llmperf.adapters.discovery import DiscoveredServer
from tests.api.conftest import HEADERS


def found(port, kind="llama.cpp"):
    return DiscoveredServer(
        url=f"http://127.0.0.1:{port}",
        port=port,
        kind=kind,
        process="llama-server.exe",
        pid=11,
        models=["bonsai"],
        loaded=[],
        build="b1",
    )


def test_scan_lists_servers_with_monitorable_flag(env):
    env.discovered = [found(8080), found(11434, kind="ollama")]
    body = env.client.post("/api/discovery/scan", headers=HEADERS).json()
    assert [(s["port"], s["kind"], s["monitorable"]) for s in body["servers"]] == [
        (8080, "llama.cpp", True),
        (11434, "ollama", False),
    ]
    assert body["watched"] == "http://127.0.0.1:8080"


def test_watch_switches_monitored_server(env):
    env.discovered = [found(8081)]
    env.client.post("/api/discovery/scan", headers=HEADERS)
    response = env.client.post(
        "/api/discovery/watch", headers=HEADERS, json={"url": "http://127.0.0.1:8081"}
    )
    assert response.json()["watched"] == "http://127.0.0.1:8081"
    assert env.context.probe.default_url == "http://127.0.0.1:8081"


def test_watch_rejects_unknown_or_unsupported_url(env):
    env.discovered = [found(11434, kind="ollama")]
    env.client.post("/api/discovery/scan", headers=HEADERS)
    for url in ("http://127.0.0.1:11434", "http://evil.example:80"):
        response = env.client.post("/api/discovery/watch", headers=HEADERS, json={"url": url})
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "discovery.not_monitorable"
