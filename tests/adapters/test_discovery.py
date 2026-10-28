from types import SimpleNamespace

import httpx
import psutil

from llmperf.adapters.discovery import listening_ports, probe_port

LLAMA_PROPS = {
    "build_info": "b10683-d8f26eec7",
    "model_alias": "bonsai-2-27b",
    "default_generation_settings": {"n_ctx": 16384},
}


def handler(request: httpx.Request) -> httpx.Response:
    port, path = request.url.port, request.url.path
    if port == 8080 and path == "/props":
        return httpx.Response(200, json=LLAMA_PROPS)
    if port == 11434 and path == "/api/tags":
        return httpx.Response(200, json={"models": [{"name": "qwen3:8b"}, {"name": "llama3.2:3b"}]})
    if port == 11434 and path == "/api/ps":
        return httpx.Response(200, json={"models": [{"name": "qwen3:8b"}]})
    if port == 1234 and path == "/v1/models":
        return httpx.Response(200, json={"data": [{"id": "google/gemma-3-12b"}]})
    if port == 5000:
        return httpx.Response(200, text="<html>not a model server</html>")
    return httpx.Response(404)


def client():
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_detects_llama_cpp_with_model_and_build():
    server = await probe_port(client(), 8080, process="llama-server.exe", pid=11200)
    assert (server.kind, server.models, server.build) == (
        "llama.cpp",
        ["bonsai-2-27b"],
        "b10683-d8f26eec7",
    )
    assert server.url == "http://127.0.0.1:8080"
    assert server.monitorable is True


async def test_detects_ollama_installed_and_loaded_models():
    server = await probe_port(client(), 11434, process="ollama.exe", pid=33120)
    assert server.kind == "ollama"
    assert server.models == ["qwen3:8b", "llama3.2:3b"]
    assert server.loaded == ["qwen3:8b"]
    assert server.monitorable is False


async def test_openai_compatible_named_by_process():
    server = await probe_port(client(), 1234, process="LM Studio.exe", pid=7)
    assert (server.kind, server.models) == ("lm-studio", ["google/gemma-3-12b"])


async def test_non_model_port_is_ignored():
    assert await probe_port(client(), 5000, process="python.exe", pid=9) is None


async def test_closed_port_is_ignored():
    def refuse(request):
        raise httpx.ConnectError("refused", request=request)

    dead = httpx.AsyncClient(transport=httpx.MockTransport(refuse))
    assert await probe_port(dead, 9999, process="x", pid=1) is None


def test_listening_ports_keeps_local_listeners_only(monkeypatch):
    def conn(ip, port, status=psutil.CONN_LISTEN, pid=10):
        return SimpleNamespace(laddr=SimpleNamespace(ip=ip, port=port), status=status, pid=pid)

    connections = [
        conn("127.0.0.1", 8080),
        conn("0.0.0.0", 11434),
        conn("::", 11434),
        conn("192.168.1.5", 3000),
        conn("127.0.0.1", 9000, status="ESTABLISHED"),
        conn("127.0.0.1", 8765),
    ]
    monkeypatch.setattr(psutil, "net_connections", lambda kind: connections)
    monkeypatch.setattr(psutil, "Process", lambda pid: SimpleNamespace(name=lambda: "proc.exe"))
    ports = listening_ports(exclude={8765})
    assert [p.port for p in ports] == [8080, 11434]
