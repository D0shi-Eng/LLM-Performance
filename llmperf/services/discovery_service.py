"""خدمة الاستكشاف: تفحص كل المنافذ المحلية بالتوازي وتحتفظ بآخر نتيجة."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from llmperf.adapters.discovery import DiscoveredServer, ListeningPort

_log = logging.getLogger(__name__)
_CONCURRENCY = 16

ProbeFn = Callable[[int, str, int], Awaitable[DiscoveredServer | None]]


class DiscoveryService:
    def __init__(
        self,
        scan_ports: Callable[[set[int]], list[ListeningPort]],
        probe: ProbeFn,
        exclude_ports: set[int] | None = None,
    ) -> None:
        self._scan_ports = scan_ports
        self._probe = probe
        self._exclude = exclude_ports or set()
        self._last: list[DiscoveredServer] = []

    def last(self) -> list[DiscoveredServer]:
        return list(self._last)

    async def scan(self) -> list[DiscoveredServer]:
        ports = await asyncio.to_thread(self._scan_ports, self._exclude)
        limit = asyncio.Semaphore(_CONCURRENCY)

        async def check(item: ListeningPort) -> DiscoveredServer | None:
            async with limit:
                try:
                    return await self._probe(item.port, item.process, item.pid)
                except Exception:
                    # منفذ غريب السلوك لا يُفشل الفحص كله
                    _log.debug("Probe failed on port %s", item.port, exc_info=True)
                    return None

        results = await asyncio.gather(*(check(item) for item in ports))
        self._last = sorted((r for r in results if r is not None), key=lambda s: s.port)
        _log.info(
            "Port scan: %d listening ports, %d model servers %s",
            len(ports),
            len(self._last),
            [f"{s.kind}:{s.port}" for s in self._last],
        )
        return self.last()
