import pytest

from llmperf.adapters.windows.services import SERVICES_PATH
from llmperf.domain.presets import PRESETS, validate_presets
from llmperf.domain.tweaks import BALANCED, HIGH_PERFORMANCE, TweakError
from llmperf.services.preset_service import PresetService
from tests.services.test_tweak_service import World


@pytest.fixture
def world(tmp_path):
    world = World(tmp_path)
    for name in ("DiagTrack", "dmwappushservice"):
        world.registry.write("HKLM", f"{SERVICES_PATH}\\{name}", "Start", 2)
    world.presets = PresetService(world.service, new_batch=lambda preset: f"{preset}-1")
    return world


def test_every_preset_item_passes_catalog_validation():
    validate_presets()
    assert set(PRESETS) == {"gaming", "ai", "privacy"}


def test_preview_shows_what_will_change(world):
    preview = {(p.tweak, p.target): p for p in world.presets.preview("gaming")}
    plan = preview[("power_plan", "")]
    assert (plan.current, plan.value, plan.will_change) == (BALANCED, HIGH_PERFORMANCE, True)
    assert preview[("power_throttling", "")].needs_admin is True


def test_apply_is_one_batch_and_reports_each_item(world):
    result = world.presets.apply("gaming")
    assert result.batch == "gaming-1"
    outcomes = {item.tweak: item.outcome for item in result.items}
    assert outcomes["power_plan"] == "applied"
    assert {c.batch for c in world.journal.all() if c.status == "applied"} == {"gaming-1"}


def test_items_needing_helper_fail_alone_without_stopping_the_preset(world):
    world.helper.available = False
    outcomes = {item.tweak: item.outcome for item in world.presets.apply("gaming").items}
    assert outcomes["power_throttling"] == "helper.unavailable"
    assert outcomes["game_mode"] == "applied"


def test_second_application_is_all_unchanged(world):
    world.presets.apply("privacy")
    second = PresetService(world.service, new_batch=lambda p: "privacy-2").apply("privacy")
    assert {item.outcome for item in second.items} == {"unchanged"}
    assert second.applied == 0


def test_undo_restores_everything_the_preset_changed(world):
    world.presets.apply("privacy")
    reverted, skipped = world.presets.revert("privacy-1")
    assert skipped == []
    assert len(reverted) == len(PRESETS["privacy"])
    assert world.registry.read("HKLM", f"{SERVICES_PATH}\\DiagTrack", "Start") == 2
    assert world.drivers["telemetry"].read("") is True


def test_undo_leaves_later_manual_changes_alone(world):
    world.presets.apply("gaming")
    world.service.apply("power_plan", "", BALANCED)
    _reverted, skipped = world.presets.revert("gaming-1")
    assert len(skipped) == 1
    assert world.plan.plan == BALANCED


def test_unknown_preset_and_batch(world):
    with pytest.raises(TweakError) as unknown:
        world.presets.apply("turbo")
    assert unknown.value.code == "preset.unknown"
    with pytest.raises(TweakError) as missing:
        world.presets.revert("nope-1")
    assert missing.value.code == "change.not_found"
