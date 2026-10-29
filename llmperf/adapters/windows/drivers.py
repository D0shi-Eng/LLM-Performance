"""مشغّلات الكتالوج الحقيقية؛ نفس الخريطة تستخدمها الأداة (للقراءة) والمساعد (للكتابة)."""

from __future__ import annotations

from llmperf.adapters.windows.power import GpuPowerDriver, PowerPlanDriver
from llmperf.adapters.windows.process_priority import ProcessPriorityDriver
from llmperf.adapters.windows.startup_apps import StartupAppsDriver
from llmperf.adapters.windows.toggles import GAME_MODE, HAGS, ToggleDriver
from llmperf.domain.ports import Registry, TweakDriver


def build_drivers(
    registry: Registry, gpu_power: TweakDriver | None = None
) -> dict[str, TweakDriver]:
    return {
        "power_plan": PowerPlanDriver(),
        "game_mode": ToggleDriver(registry, GAME_MODE),
        "hags": ToggleDriver(registry, HAGS),
        "gpu_power_limit": gpu_power or GpuPowerDriver(),
        "startup_app": StartupAppsDriver(registry),
        "process_priority": ProcessPriorityDriver(registry),
    }
