"""مشغّلات الكتالوج الحقيقية؛ نفس الخريطة تستخدمها الأداة (للقراءة) والمساعد (للكتابة)."""

from __future__ import annotations

from llmperf.adapters.windows.power import GpuPowerDriver, PowerPlanDriver
from llmperf.adapters.windows.process_priority import ProcessPriorityDriver
from llmperf.adapters.windows.services import ServiceStartDriver
from llmperf.adapters.windows.startup_apps import StartupAppsDriver
from llmperf.adapters.windows.toggles import REGISTRY_TOGGLES, ToggleDriver
from llmperf.domain.ports import Registry, TweakDriver


def build_drivers(
    registry: Registry,
    gpu_power: TweakDriver | None = None,
    power_plan: TweakDriver | None = None,
) -> dict[str, TweakDriver]:
    """نفس الخريطة للنظام الحقيقي والوضع الوهمي؛ المصدر وحده يختلف (سجل حقيقي أو في الذاكرة)."""
    toggles: dict[str, TweakDriver] = {
        tweak_id: ToggleDriver(registry, toggle) for tweak_id, toggle in REGISTRY_TOGGLES.items()
    }
    return {
        **toggles,
        "power_plan": power_plan or PowerPlanDriver(),
        "gpu_power_limit": gpu_power or GpuPowerDriver(),
        "startup_app": StartupAppsDriver(registry),
        "process_priority": ProcessPriorityDriver(registry),
        "service_startup": ServiceStartDriver(registry),
    }
