import pytest

from llmperf.adapters.journal_store import JournalStore
from llmperf.adapters.windows.process_priority import ProcessPriorityDriver
from llmperf.adapters.windows.startup_apps import RUN_PATH, StartupAppsDriver
from llmperf.adapters.windows.toggles import GAME_MODE, HAGS, ToggleDriver
from llmperf.dev.fake_helper import InProcessHelper
from llmperf.dev.memory_registry import MemoryRegistry
from llmperf.domain.tweaks import BALANCED, HIGH_PERFORMANCE, TweakError
from llmperf.services.tweak_service import TweakService


class PlanDriver:
    def __init__(self, sticky=True):
        self.plan = BALANCED
        self.sticky = sticky

    def read(self, target):
        return self.plan

    def write(self, target, value):
        if self.sticky:
            self.plan = value


class PowerDriver:
    def __init__(self):
        self.watts = 180

    def bounds(self):
        return 100, 200, 180

    def read(self, target):
        return self.watts

    def write(self, target, value):
        self.watts = value


class World:
    def __init__(self, tmp_path, plan_sticks=True):
        self.registry = MemoryRegistry({("HKCU", RUN_PATH): {"Discord": "discord.exe"}})
        self.plan = PlanDriver(plan_sticks)
        self.power = PowerDriver()
        self.drivers = {
            "power_plan": self.plan,
            "game_mode": ToggleDriver(self.registry, GAME_MODE),
            "hags": ToggleDriver(self.registry, HAGS),
            "gpu_power_limit": self.power,
            "startup_app": StartupAppsDriver(self.registry),
            "process_priority": ProcessPriorityDriver(self.registry),
        }
        self.helper = InProcessHelper(self.drivers)
        self.journal = JournalStore(tmp_path / "changes.jsonl")
        self.service = TweakService(self.drivers, self.journal, self.helper)


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


def code_of(fn):
    with pytest.raises(TweakError) as info:
        fn()
    return info.value.code


def test_user_level_change_is_applied_locally_and_logged(world):
    change = world.service.apply("game_mode", "", True)
    assert (change.before, change.after, change.status) == (None, True, "applied")
    assert world.helper.requests == []


def test_admin_change_goes_through_the_helper(world):
    world.service.apply("hags", "", True)
    assert [r.tweak for r in world.helper.requests] == ["hags"]


def test_admin_change_without_helper_is_refused_and_logged(world):
    world.helper.available = False
    assert code_of(lambda: world.service.apply("hags", "", True)) == "helper.unavailable"
    assert world.journal.all()[-1].status == "failed"


def test_unchanged_value_is_not_logged(world):
    world.service.apply("game_mode", "", True)
    assert code_of(lambda: world.service.apply("game_mode", "", True)) == "tweak.unchanged"
    assert len(world.journal.all()) == 1


def test_change_that_does_not_stick_is_failed_and_restored(tmp_path):
    world = World(tmp_path, plan_sticks=False)
    assert code_of(lambda: world.service.apply("power_plan", "", HIGH_PERFORMANCE)) == (
        "tweak.verify_failed"
    )
    assert world.plan.plan == BALANCED
    assert world.journal.all()[-1].error == "tweak.verify_failed"


def test_revert_restores_the_original_absent_value(world):
    change = world.service.apply("game_mode", "", False)
    world.service.revert(change.id)
    assert world.registry.read("HKCU", GAME_MODE.path, GAME_MODE.name) is None
    assert world.journal.all()[0].status == "reverted"


def test_revert_all_returns_machine_to_original_state(world):
    world.service.apply("gpu_power_limit", "", 150)
    world.service.apply("gpu_power_limit", "", 140)
    world.service.apply("startup_app", "user:Discord", False)
    assert world.service.revert_all() == [3, 2, 1]
    assert world.power.watts == 180
    assert world.drivers["startup_app"].read("user:Discord") is True


def test_power_limit_is_reapplied_after_reboot(world):
    world.service.apply("gpu_power_limit", "", 150)
    world.power.watts = 180  # إعادة تشغيل الجهاز أعادت الحد الافتراضي
    assert world.service.reapply() == 1
    assert world.power.watts == 150
    assert world.service.reapply() == 0


def test_list_expands_targets_and_reports_bounds(world):
    views = world.service.list()
    startup = [v for v in views if v.id == "startup_app"]
    assert [(v.target, v.value, v.requires_admin) for v in startup] == [
        ("user:Discord", True, False)
    ]
    power = next(v for v in views if v.id == "gpu_power_limit")
    assert power.bounds == (100, 200, 180)
    priority = next(v for v in views if v.id == "process_priority")
    assert (priority.target, priority.value) == ("llama-server.exe", None)


def test_invalid_user_value_never_reaches_any_driver(world):
    assert code_of(lambda: world.service.apply("process_priority", "x.exe", "realtime")) == (
        "tweak.invalid_value"
    )
    assert world.helper.requests == []


def test_restore_point_through_helper(world):
    assert world.service.create_restore_point() == "created"
    world.helper.available = False
    assert code_of(world.service.create_restore_point) == "helper.unavailable"
