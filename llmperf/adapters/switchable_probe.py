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
        self._owned = False
        self._url = default_url
        self._current = factory(default_url, Ownership.EXTERNAL)

    @property
    def default_url(self) -> str:
        return self._default_url

    @property
    def current_url(self) -> str:
        """الخادم المراقَب الآن (المملوك إن كان يعمل، وإلا الخارجي)؛ المحادثة تتحدث معه."""
        return self._url

    async def read(self) -> ServerReading:
        return await self._current.read()

    def target(self, url: str, ownership: Ownership) -> None:
        # مسبار جديد يعني متتبع سرعة جديدًا؛ لا نخلط عدّادات خادمين مختلفين
        self._owned = ownership is Ownership.OWNED
        self._url = url
        self._current = self._factory(url, ownership)

    def reset(self) -> None:
        self.target(self._default_url, Ownership.EXTERNAL)

    def set_default(self, url: str) -> None:
        """يغيّر الخادم الخارجي المراقَب؛ الخادم المملوك الجاري يبقى مراقبًا حتى يتوقف."""
        self._default_url = url
        if not self._owned:
            self.reset()
