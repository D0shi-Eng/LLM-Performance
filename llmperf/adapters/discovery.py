"""استكشاف خوادم النماذج المحلية تلقائيًا: كل منفذ يستمع محليًا يُفحص بطلبات GET فقط.

التعرّف حسب واجهة كل نوع: llama.cpp عبر /props، وOllama عبر /api/tags، وأي خادم
متوافق مع OpenAI (LM Studio، vLLM، Jan...) عبر /v1/models.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import httpx
import psutil

LOCALHOST = "127.0.0.1"
_LOCAL_BIND = {"127.0.0.1", "0.0.0.0", "::", "::1"}
_PROBE_TIMEOUT_S = 0.6

# الأنواع التي تستطيع الأداة مراقبتها وقياسها مباشرة
_MONITORABLE = {"llama.cpp"}

_PROCESS_NAMES = {"lm studio": "lm-studio", "lms": "lm-studio", "jan": "jan", "vllm": "vllm"}


@dataclass(frozen=True)
class ListeningPort:
    port: int
    pid: int
    process: str


@dataclass(frozen=True)
class DiscoveredServer:
    url: str
    port: int
    kind: str
    process: str
    pid: int
    models: list[str] = field(default_factory=list)
    loaded: list[str] = field(default_factory=list)
    build: str | None = None

    @property
    def monitorable(self) -> bool:
        return self.kind in _MONITORABLE


def listening_ports(exclude: set[int]) -> list[ListeningPort]:
    found: dict[int, ListeningPort] = {}
    for connection in psutil.net_connections(kind="tcp"):
        if connection.status != psutil.CONN_LISTEN or connection.laddr.ip not in _LOCAL_BIND:
            continue
        port = connection.laddr.port
        if port in exclude or port in found:
            continue
        found[port] = ListeningPort(port, connection.pid or 0, _process_name(connection.pid))
    return sorted(found.values(), key=lambda item: item.port)


async def probe_port(
    client: httpx.AsyncClient, port: int, process: str, pid: int
) -> DiscoveredServer | None:
    base = f"http://{LOCALHOST}:{port}"
    found = DiscoveredServer(url=base, port=port, kind="", process=process, pid=pid)

    props = await _get_json(client, f"{base}/props")
    if isinstance(props, dict) and (
        "build_info" in props or "default_generation_settings" in props
    ):
        alias = props.get("model_alias") or _basename(props.get("model_path"))
        return _with(
            found, kind="llama.cpp", models=[alias] if alias else [], build=props.get("build_info")
        )

    tags = await _get_json(client, f"{base}/api/tags")
    if isinstance(tags, dict) and isinstance(tags.get("models"), list):
        running = await _get_json(client, f"{base}/api/ps")
        return _with(
            found,
            kind="ollama",
            models=_names(tags["models"], "name"),
            loaded=_names(running.get("models", []), "name") if isinstance(running, dict) else [],
        )

    listing = await _get_json(client, f"{base}/v1/models")
    if isinstance(listing, dict) and isinstance(listing.get("data"), list):
        return _with(found, kind=_openai_kind(process), models=_names(listing["data"], "id"))
    return None


def _with(server: DiscoveredServer, **changes: Any) -> DiscoveredServer:
    return DiscoveredServer(**{**server.__dict__, **changes})


def _openai_kind(process: str) -> str:
    lowered = process.lower()
    return next((kind for key, kind in _PROCESS_NAMES.items() if key in lowered), "openai")


def _names(items: list[Any], key: str) -> list[str]:
    return [str(item[key]) for item in items if isinstance(item, dict) and item.get(key)]


def _basename(path: object) -> str | None:
    if not isinstance(path, str) or not path:
        return None
    return path.replace("\\", "/").rsplit("/", 1)[-1]


async def _get_json(client: httpx.AsyncClient, url: str) -> object:
    try:
        response = await client.get(url, timeout=_PROBE_TIMEOUT_S)
    except httpx.HTTPError:
        return None
    if response.status_code != 200:
        return None
    try:
        return response.json()
    except ValueError:
        return None


def _process_name(pid: int | None) -> str:
    if not pid:
        return "unknown"
    try:
        return psutil.Process(pid).name()
    except psutil.Error:
        return "unknown"
