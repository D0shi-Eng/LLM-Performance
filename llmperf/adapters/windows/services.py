"""نوع بدء خدمات ويندوز (تلقائي/يدوي/معطل) لقائمة مغلقة من الخدمات، عبر قيمة Start.

التغيير يسري بعد إعادة التشغيل ولا يوقف الخدمة الآن، فلا ينقطع شيء أثناء العمل.
القيم غير المعروفة (خدمات نظام 0/1) لا تُقرأ ولا تُكتب أبدًا.
"""

from __future__ import annotations

from llmperf.domain.ports import Registry
from llmperf.domain.tweaks import SERVICES, TweakError, TweakValue

SERVICES_PATH = r"SYSTEM\CurrentControlSet\Services"
_START = {"automatic": 2, "manual": 3, "disabled": 4}
_NAMES = {code: name for name, code in _START.items()}


class ServiceStartDriver:
    def __init__(self, registry: Registry) -> None:
        self._registry = registry

    def targets(self) -> list[str]:
        return [name for name in SERVICES if self._raw(name) in _NAMES]

    def read(self, target: str) -> TweakValue:
        raw = self._raw(target)
        if raw not in _NAMES:
            raise TweakError("tweak.target_not_found", target=target)
        return _NAMES[raw]

    def write(self, target: str, value: TweakValue) -> None:
        # لا "حذف" لقيمة Start أبدًا: حذفها يعطّل الخدمة بشكل غير متوقع
        if value not in _START:
            raise TweakError("tweak.invalid_value", tweak="service_startup")
        self.read(target)
        self._registry.write("HKLM", f"{SERVICES_PATH}\\{target}", "Start", _START[str(value)])

    def _raw(self, name: str) -> object | None:
        return self._registry.read("HKLM", f"{SERVICES_PATH}\\{name}", "Start")
