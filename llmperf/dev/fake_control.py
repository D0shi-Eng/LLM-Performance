"""مركز تحكم وهمي كامل للوضع الوهمي واختبارات الـAPI: سجل في الذاكرة ومساعد داخل العملية.

نفس الخدمات والمشغّلات الحقيقية تعمل فوقه، فلا يختلف المسار المختبَر عن الحقيقي إلا في المصدر.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from llmperf.adapters.journal_store import JournalStore
from llmperf.adapters.windows.process_priority import ProcessPriorityDriver
from llmperf.adapters.windows.startup_apps import APPROVED_PATH, RUN_PATH, StartupAppsDriver
from llmperf.adapters.windows.toggles import GAME_MODE, HAGS, ToggleDriver
from llmperf.dev.fake_helper import FakeHelperControl, InProcessHelper
from llmperf.dev.memory_registry import MemoryRegistry
from llmperf.domain.tweaks import BALANCED, TweakError, TweakValue
from llmperf.services.helper_service import HelperDeps, HelperService
from llmperf.services.tweak_service import TweakService

_STARTUP_SEED = {
    ("HKCU", RUN_PATH): {
        "Discord": r"C:\Users\me\AppData\Local\Discord\Update.exe --processStart Discord.exe",
        "Steam": r'"C:\Program Files (x86)\Steam\steam.exe" -silent',
    },
    ("HKLM", RUN_PATH): {"SecurityHealth": r"%windir%\system32\SecurityHealthSystray.exe"},
    ("HKCU", APPROVED_PATH): {"Steam": bytes([3]) + bytes(11)},
}


class FakePlanDriver:
    def __init__(self) -> None:
        self.plan = BALANCED

    def read(self, target: str) -> TweakValue:
        return self.plan

    def write(self, target: str, value: TweakValue) -> None:
        self.plan = str(value)


class FakePowerDriver:
    """حدود RTX 5060 Ti الفعلية: 150–180 واط، والافتراضي 180."""

    def __init__(self) -> None:
        self.watts = 180

    def bounds(self) -> tuple[int, int, int]:
        return 150, 180, 180

    def read(self, target: str) -> TweakValue:
        return self.watts

    def write(self, target: str, value: TweakValue) -> None:
        low, high, _ = self.bounds()
        watts = int(value or 0)
        if not low <= watts <= high:
            raise TweakError("tweak.out_of_range", tweak="gpu_power_limit", min=low, max=high)
        self.watts = watts


@dataclass(frozen=True)
class FakeControl:
    tweaks: TweakService
    helper: HelperService
    registry: MemoryRegistry
    channel: InProcessHelper
    task: FakeHelperControl


def build_fake_control(journal_path: Path) -> FakeControl:
    registry = MemoryRegistry(_STARTUP_SEED)
    drivers = {
        "power_plan": FakePlanDriver(),
        "game_mode": ToggleDriver(registry, GAME_MODE),
        "hags": ToggleDriver(registry, HAGS),
        "gpu_power_limit": FakePowerDriver(),
        "startup_app": StartupAppsDriver(registry),
        "process_priority": ProcessPriorityDriver(registry),
    }
    channel = InProcessHelper(drivers)
    task = FakeHelperControl(channel)
    tweaks = TweakService(drivers, JournalStore(journal_path), channel)
    helper = HelperService(
        HelperDeps(
            channel=channel,
            task_exists=task.task_exists,
            run_task=task.run_task,
            request_install=task.request_install,
            request_uninstall=task.request_uninstall,
            on_ready=tweaks.reapply,
        )
    )
    return FakeControl(tweaks, helper, registry, channel, task)
