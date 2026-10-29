"""مركز تحكم وهمي كامل للوضع الوهمي واختبارات الـAPI: سجل في الذاكرة ومساعد داخل العملية.

نفس الخدمات والمشغّلات الحقيقية تعمل فوقه، فلا يختلف المسار المختبَر عن الحقيقي إلا في المصدر.
"""

from __future__ import annotations

import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from llmperf.adapters.journal_store import JournalStore
from llmperf.adapters.presentmon import read_frame_times
from llmperf.adapters.session_meta import SessionMetaStore
from llmperf.adapters.windows.drivers import build_drivers
from llmperf.adapters.windows.services import SERVICES_PATH
from llmperf.adapters.windows.startup_apps import APPROVED_PATH, RUN_PATH
from llmperf.dev.fake_helper import FakeHelperControl, InProcessHelper
from llmperf.dev.memory_registry import MemoryRegistry
from llmperf.domain.tweaks import BALANCED, TweakError, TweakValue
from llmperf.services.capture_service import CaptureService, SensorWindow
from llmperf.services.helper_service import HelperDeps, HelperService
from llmperf.services.tweak_service import TweakService

_STARTUP_SEED = {
    ("HKCU", RUN_PATH): {
        "Discord": r"C:\Users\me\AppData\Local\Discord\Update.exe --processStart Discord.exe",
        "Steam": r'"C:\Program Files (x86)\Steam\steam.exe" -silent',
    },
    ("HKLM", RUN_PATH): {"SecurityHealth": r"%windir%\system32\SecurityHealthSystray.exe"},
    ("HKCU", APPROVED_PATH): {"Steam": bytes([3]) + bytes(11)},
    # خدمات وهمية بقيمها الافتراضية في ويندوز 11
    **{
        ("HKLM", rf"{SERVICES_PATH}\{name}"): {"Start": start}
        for name, start in (
            ("DiagTrack", 2),
            ("dmwappushservice", 3),
            ("SysMain", 2),
            ("WSearch", 2),
        )
    },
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
    captures: CaptureService


def fake_capture(folder: Path) -> Callable[[str, int], str]:
    """التقاط وهمي فوري: ~144 إطارًا/ث مع تقطيع خفيف، يُكتب كملف PresentMon حقيقي الشكل."""

    def capture(process: str, seconds: int) -> str:
        folder.mkdir(parents=True, exist_ok=True)
        name = f"{time.strftime('%Y%m%d-%H%M%S')}_{process}.csv"
        rng = random.Random(name)
        rows = [
            f"{process},1,{rng.choice([6.9] * 60 + [7.2] * 30 + [21.0]):.2f}"
            for _ in range(seconds * 144)
        ]
        header = "Application,ProcessID,MsBetweenPresents"
        (folder / name).write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")
        return name

    return capture


def build_fake_control(
    journal_path: Path,
    captures_dir: Path | None = None,
    sensor_window: SensorWindow = lambda start, end: None,
) -> FakeControl:
    registry = MemoryRegistry(_STARTUP_SEED)
    drivers = build_drivers(registry, gpu_power=FakePowerDriver(), power_plan=FakePlanDriver())
    folder = captures_dir or journal_path.parent / "fake-captures"
    channel = InProcessHelper(drivers, capture=fake_capture(folder))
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
    meta = SessionMetaStore(folder)
    captures = CaptureService(
        channel,
        list_files=lambda: [path.name for path in folder.glob("*.csv")],
        read_frames=lambda name: read_frame_times(folder / name),
        capturing=lambda: False,
        # الالتقاط الوهمي فوري، فلا داعي لانتظار مدة الالتقاط
        now=lambda: float("inf"),
        sensor_window=sensor_window,
        load_meta=meta.load,
        save_meta=meta.save,
    )
    return FakeControl(tweaks, helper, registry, channel, task, captures)
