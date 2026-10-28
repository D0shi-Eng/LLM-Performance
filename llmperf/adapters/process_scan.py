"""مسح العمليات الجارية: خوادم llama خارجية، ومن يستمع على منفذ معيّن."""

from __future__ import annotations

from dataclasses import dataclass

import psutil

_LLAMA_PREFIX = "llama-server"


@dataclass(frozen=True)
class RunningServer:
    pid: int
    argv: list[str]


def find_llama_servers(exclude_pids: set[int]) -> list[RunningServer]:
    found: list[RunningServer] = []
    for process in psutil.process_iter(["pid", "name", "cmdline"]):
        info = process.info
        name = (info.get("name") or "").lower()
        if not name.startswith(_LLAMA_PREFIX) or info["pid"] in exclude_pids:
            continue
        argv = list(info.get("cmdline") or [])
        # عملية بلا وسائط (لا صلاحية لقراءتها) لا يمكن استيرادها
        if len(argv) > 1:
            found.append(RunningServer(pid=info["pid"], argv=argv))
    return found


def port_owner(port: int) -> str | None:
    """اسم العملية التي تستمع على المنفذ محليًا، أو None إن كان حرًا."""
    for connection in psutil.net_connections(kind="tcp"):
        if connection.status != psutil.CONN_LISTEN or connection.laddr.port != port:
            continue
        try:
            return psutil.Process(connection.pid).name() if connection.pid else "unknown"
        except psutil.Error:
            return "unknown"
    return None
