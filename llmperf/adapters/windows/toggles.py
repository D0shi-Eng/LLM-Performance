"""إعدادات تشغيل/إيقاف بقيمة DWORD واحدة في السجل.

None في on/off تعني "احذف القيمة": هكذا تعمل سياسات ويندوز (Policies)، فإيقاف السياسة
يكون بحذفها لا بكتابة قيمة معاكسة، فيعود ويندوز لسلوكه الافتراضي تمامًا.
"""

from __future__ import annotations

from dataclasses import dataclass

from llmperf.domain.ports import Hive, Registry
from llmperf.domain.tweaks import TweakValue

_CDM = r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager"
_POLICIES = r"SOFTWARE\Policies\Microsoft"


@dataclass(frozen=True)
class DwordToggle:
    hive: Hive
    path: str
    name: str
    on: int | None
    off: int | None


# المعرّف ← موقعه في السجل؛ True = الميزة تعمل (السلوك الافتراضي لويندوز في أغلبها)
REGISTRY_TOGGLES: dict[str, DwordToggle] = {
    "game_mode": DwordToggle("HKCU", r"Software\Microsoft\GameBar", "AutoGameModeEnabled", 1, 0),
    # HwSchMode: 2 = مفعّلة، 1 = معطّلة؛ تحتاج إعادة تشغيل الجهاز
    "hags": DwordToggle(
        "HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "HwSchMode", 2, 1
    ),
    "telemetry": DwordToggle(
        "HKLM", rf"{_POLICIES}\Windows\DataCollection", "AllowTelemetry", None, 0
    ),
    "advertising_id": DwordToggle(
        "HKCU", r"Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo", "Enabled", 1, 0
    ),
    "tailored_experiences": DwordToggle(
        "HKCU",
        r"Software\Microsoft\Windows\CurrentVersion\Privacy",
        "TailoredExperiencesWithDiagnosticDataEnabled",
        1,
        0,
    ),
    "promoted_apps": DwordToggle("HKCU", _CDM, "SilentInstalledAppsEnabled", 1, 0),
    "search_web_results": DwordToggle(
        "HKCU",
        r"Software\Policies\Microsoft\Windows\Explorer",
        "DisableSearchBoxSuggestions",
        None,
        1,
    ),
    "copilot": DwordToggle(
        "HKCU",
        r"Software\Policies\Microsoft\Windows\WindowsCopilot",
        "TurnOffWindowsCopilot",
        None,
        1,
    ),
    "widgets": DwordToggle("HKLM", rf"{_POLICIES}\Dsh", "AllowNewsAndInterests", None, 0),
    "activity_history": DwordToggle(
        "HKLM", rf"{_POLICIES}\Windows\System", "PublishUserActivities", None, 0
    ),
    "game_capture": DwordToggle(
        "HKCU", r"Software\Microsoft\Windows\CurrentVersion\GameDVR", "AppCaptureEnabled", 1, 0
    ),
    "background_apps": DwordToggle(
        "HKCU",
        r"Software\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications",
        "GlobalUserDisabled",
        0,
        1,
    ),
    "power_throttling": DwordToggle(
        "HKLM",
        r"SYSTEM\CurrentControlSet\Control\Power\PowerThrottling",
        "PowerThrottlingOff",
        None,
        1,
    ),
    # 2 = "أفضل أداء" في خيارات الأداء؛ حذفها يعيد اختيار ويندوز
    "visual_effects_performance": DwordToggle(
        "HKCU",
        r"Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects",
        "VisualFXSetting",
        2,
        None,
    ),
}

GAME_MODE = REGISTRY_TOGGLES["game_mode"]
HAGS = REGISTRY_TOGGLES["hags"]


class ToggleDriver:
    def __init__(self, registry: Registry, toggle: DwordToggle) -> None:
        self._registry = registry
        self._toggle = toggle

    def read(self, target: str) -> TweakValue:
        toggle = self._toggle
        raw = self._registry.read(toggle.hive, toggle.path, toggle.name)
        if raw is None:
            # الغياب له معنى فقط إن كان أحد الطرفين "حذف"؛ وإلا فهو حال غير مضبوط
            if toggle.on is None:
                return True
            return False if toggle.off is None else None
        # أي قيمة غير قيمة التشغيل تُعامل كإيقاف (مثل HwSchMode=0 القديمة)
        return raw == toggle.on

    def write(self, target: str, value: TweakValue) -> None:
        toggle = self._toggle
        wanted = None if value is None else (toggle.on if value else toggle.off)
        if wanted is None:
            self._registry.delete(toggle.hive, toggle.path, toggle.name)
            return
        self._registry.write(toggle.hive, toggle.path, toggle.name, wanted)
