import pytest

from llmperf.domain.tweaks import BALANCED, HIGH_PERFORMANCE
from llmperf.services.game_booster import GameBooster
from llmperf.services.game_watcher import GameSettings, GameWatcher
from llmperf.services.preset_service import PresetService
from tests.services.test_game_watcher import FakeProfiles, FakeSupervisor
from tests.services.test_tweak_service import World


@pytest.fixture
def world(tmp_path):
    world = World(tmp_path)
    counter = iter(range(1, 100))
    world.booster = GameBooster(
        PresetService(world.service, new_batch=lambda p: f"{p}-{next(counter)}")
    )
    return world


async def test_boost_applies_gaming_preset_and_undoes_it_after_the_game(world):
    await world.booster.update("cs2.exe")
    assert world.booster.active
    assert world.plan.plan == HIGH_PERFORMANCE
    await world.booster.update("cs2.exe")
    assert len({c.batch for c in world.journal.all() if c.batch}) == 1
    await world.booster.update(None)
    assert not world.booster.active
    assert world.plan.plan == BALANCED


async def test_nothing_to_undo_when_everything_was_already_applied(world):
    await world.booster.update("cs2.exe")
    await world.booster.update(None)
    world.plan.plan = HIGH_PERFORMANCE
    PresetService(world.service, new_batch=lambda p: "manual-1").apply("gaming")
    await world.booster.update("cs2.exe")
    await world.booster.update(None)
    assert world.plan.plan == HIGH_PERFORMANCE


async def test_manual_change_during_play_is_kept(world):
    await world.booster.update("cs2.exe")
    world.service.apply("power_plan", "", BALANCED)
    world.service.apply("power_plan", "", "a1841308-3542-4d2b-b34f-5bbd0f7d6b6d")
    await world.booster.update(None)
    assert world.plan.plan == "a1841308-3542-4d2b-b34f-5bbd0f7d6b6d"


async def test_watcher_boosts_only_when_enabled(world):
    names = {"explorer.exe"}
    enabled = [False]
    watcher = GameWatcher(
        FakeSupervisor(running=False),
        FakeProfiles(),
        lambda: GameSettings(("cs2.exe",), False, enabled[0]),
        lambda: names,
        booster=world.booster,
    )
    names.add("cs2.exe")
    await watcher.tick()
    assert watcher.status().boosted is False
    enabled[0] = True
    await watcher.tick()
    assert watcher.status().boosted is True
    names.discard("cs2.exe")
    await watcher.tick()
    assert watcher.status().boosted is False
    assert world.plan.plan == BALANCED
