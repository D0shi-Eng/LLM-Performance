"""الأنماط: مجموعات إعدادات تُطبَّق بنقرة كدفعة واحدة ويُتراجع عنها بنقرة.

كل عنصر يمر بنفس التحقق والسجل كأي تغيير فردي؛ النمط لا يملك صلاحيات إضافية.
"""

from __future__ import annotations

from dataclasses import dataclass

from llmperf.domain.tweaks import HIGH_PERFORMANCE, TweakError, TweakValue, spec_of, validate


@dataclass(frozen=True)
class PresetItem:
    tweak: str
    target: str
    value: TweakValue


_GAMING = (
    PresetItem("power_plan", "", HIGH_PERFORMANCE),
    PresetItem("game_mode", "", True),
    PresetItem("game_capture", "", False),
    PresetItem("background_apps", "", False),
    PresetItem("power_throttling", "", False),
    PresetItem("visual_effects_performance", "", True),
)

_AI = (
    PresetItem("power_plan", "", HIGH_PERFORMANCE),
    PresetItem("power_throttling", "", False),
    PresetItem("background_apps", "", False),
    PresetItem("process_priority", "llama-server.exe", "above_normal"),
)

_PRIVACY = (
    PresetItem("telemetry", "", False),
    PresetItem("advertising_id", "", False),
    PresetItem("tailored_experiences", "", False),
    PresetItem("promoted_apps", "", False),
    PresetItem("search_web_results", "", False),
    PresetItem("copilot", "", False),
    PresetItem("widgets", "", False),
    PresetItem("activity_history", "", False),
    PresetItem("service_startup", "DiagTrack", "disabled"),
    PresetItem("service_startup", "dmwappushservice", "disabled"),
)

PRESETS: dict[str, tuple[PresetItem, ...]] = {"gaming": _GAMING, "ai": _AI, "privacy": _PRIVACY}


def preset_items(preset_id: str) -> tuple[PresetItem, ...]:
    items = PRESETS.get(preset_id)
    if items is None:
        raise TweakError("preset.unknown", preset=preset_id)
    return items


def validate_presets() -> None:
    """كل عنصر في كل نمط يجب أن يمر بتحقق الكتالوج نفسه؛ يُستدعى في الاختبارات."""
    for items in PRESETS.values():
        for item in items:
            validate(spec_of(item.tweak), item.target, item.value)
