"""مسبار قابل للتحويل: يراقب الخادم الخارجي افتراضيًا، والخادم المملوك حين تشغّله الأداة."""

from __future__ import annotations

from collections.abc import Callable

from llmperf.domain.ports import ServerProbe
from llmperf.domain.telemetry import Ownership, ServerReading

ProbeFactory = Callable[[str, Ownership], ServerProbe]


class SwitchableServerProbe:
    def __init__(self, factory: ProbeFactory, default_url: str) -> None:
        self._factory = factory
        self._default_url = default_url
        self._current = factory(default_url, Ownership.EXTERNAL)

    async def read(self) -> ServerReading:
        return await self._current.read()

    def target(self, url: str, ownership: Ownership) -> None:
        # مسبار جديد يعني متتبع سرعة جديدًا؛ لا نخلط عدّادات خادمين مختلفين
        self._current = self._factory(url, ownership)

    def reset(self) -> None:
        self.target(self._default_url, Ownership.EXTERNAL)
