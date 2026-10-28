"""نتائج استكشاف خوادم النماذج المحلية (أنواع نقية يستخدمها المحوّل والخدمات)."""

from __future__ import annotations

from dataclasses import dataclass, field

# الأنواع التي تستطيع الأداة مراقبتها وقياسها مباشرة
_MONITORABLE = {"llama.cpp"}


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
