"""إعدادات تشغيل/إيقاف بقيمة DWORD واحدة: وضع الألعاب، وجدولة GPU بالعتاد (HAGS)."""

from __future__ import annotations

from dataclasses import dataclass

from llmperf.domain.ports import Hive, Registry
from llmperf.domain.tweaks import TweakValue


@dataclass(frozen=True)
class DwordToggle:
    """قيمة واحدة تمثل on/off؛ غيابها يُقرأ None ويُستعاد بحذفها."""

    hive: Hive
    path: str
    name: str
    on: int
    off: int


GAME_MODE = DwordToggle("HKCU", r"Software\Microsoft\GameBar", "AutoGameModeEnabled", 1, 0)
# HwSchMode: 2 = مفعّلة، 1 = معطّلة؛ تحتاج إعادة تشغيل الجهاز
HAGS = DwordToggle("HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "HwSchMode", 2, 1)


class ToggleDriver:
    def __init__(self, registry: Registry, toggle: DwordToggle) -> None:
        self._registry = registry
        self._toggle = toggle

    def read(self, target: str) -> TweakValue:
        raw = self._registry.read(self._toggle.hive, self._toggle.path, self._toggle.name)
        return None if raw is None else raw == self._toggle.on

    def write(self, target: str, value: TweakValue) -> None:
        toggle = self._toggle
        if value is None:
            self._registry.delete(toggle.hive, toggle.path, toggle.name)
            return
        self._registry.write(
            toggle.hive, toggle.path, toggle.name, toggle.on if value else toggle.off
        )
