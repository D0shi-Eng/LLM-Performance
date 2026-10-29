"""برامج بدء التشغيل: تعطيل/تفعيل بنفس آلية مدير المهام (StartupApproved).

لا نحذف عنصر Run ولا نضيف عناصر جديدة؛ نغيّر علامة الموافقة فقط فيبقى التراجع ممكنًا دائمًا.
"""

from __future__ import annotations

from llmperf.domain.ports import Hive, Registry
from llmperf.domain.tweaks import TweakError, TweakValue

RUN_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
APPROVED_PATH = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
_SCOPES: dict[str, Hive] = {"user": "HKCU", "machine": "HKLM"}
# البايت الأول زوجي = مفعّل (02)، فردي = معطّل (03)؛ الباقي وقت التعطيل ويكفي أصفارًا
_ENABLED = bytes([2]) + bytes(11)
_DISABLED = bytes([3]) + bytes(11)


class StartupAppsDriver:
    def __init__(self, registry: Registry) -> None:
        self._registry = registry

    def targets(self) -> list[str]:
        return [
            f"{scope}:{name}"
            for scope, hive in _SCOPES.items()
            for name in sorted(self._registry.values(hive, RUN_PATH))
        ]

    def command(self, target: str) -> str:
        """أمر التشغيل كما هو في Run؛ يُعرض للمستخدم ليعرف ما الذي يعطّله."""
        hive, name = self._locate(target)
        return str(self._registry.values(hive, RUN_PATH)[name])

    def read(self, target: str) -> TweakValue:
        hive, name = self._locate(target)
        approved = self._registry.read(hive, APPROVED_PATH, name)
        if not isinstance(approved, bytes) or not approved:
            return True
        return approved[0] % 2 == 0

    def write(self, target: str, value: TweakValue) -> None:
        hive, name = self._locate(target)
        if value is None:
            self._registry.delete(hive, APPROVED_PATH, name)
            return
        self._registry.write(hive, APPROVED_PATH, name, _ENABLED if value else _DISABLED)

    def _locate(self, target: str) -> tuple[Hive, str]:
        scope, _, name = target.partition(":")
        hive = _SCOPES.get(scope)
        if hive is None or name not in self._registry.values(hive, RUN_PATH):
            raise TweakError("tweak.target_not_found", target=target)
        return hive, name
