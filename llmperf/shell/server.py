"""تشغيل خادم uvicorn المحلي في خيط خلفي حتى تبقى النافذة في الخيط الرئيسي."""

from __future__ import annotations

import socket
import threading
import time

import uvicorn
from fastapi import FastAPI

LOCALHOST = "127.0.0.1"
_START_TIMEOUT_S = 10.0


def find_free_port() -> int:
    with socket.socket() as probe:
        probe.bind((LOCALHOST, 0))
        return int(probe.getsockname()[1])


class BackgroundServer:
    def __init__(self, app: FastAPI, port: int) -> None:
        config = uvicorn.Config(app, host=LOCALHOST, port=port, log_level="warning")
        self._server = uvicorn.Server(config)
        self._thread = threading.Thread(target=self._server.run, name="llmperf-api", daemon=True)

    def start(self) -> None:
        self._thread.start()
        deadline = time.monotonic() + _START_TIMEOUT_S
        while not self._server.started:
            if not self._thread.is_alive() or time.monotonic() > deadline:
                raise RuntimeError("API server failed to start")
            time.sleep(0.05)

    def stop(self) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=_START_TIMEOUT_S)
