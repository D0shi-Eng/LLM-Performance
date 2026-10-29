import pytest

from llmperf.domain.tweaks import CATALOG, TweakError, needs_admin, spec_of, validate

HIGH_PLAN = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"


def codes(fn):
    with pytest.raises(TweakError) as info:
        fn()
    return info.value.code


def test_unknown_tweak_is_rejected():
    assert codes(lambda: spec_of("format_disk")) == "tweak.unknown"


def test_catalog_ids_match_their_keys():
    assert all(spec.id == key for key, spec in CATALOG.items())


@pytest.mark.parametrize("value", [True, False])
def test_toggle_accepts_booleans(value):
    validate(spec_of("game_mode"), "", value)


@pytest.mark.parametrize("value", [1, "on", None])
def test_toggle_rejects_non_booleans_from_the_user(value):
    assert codes(lambda: validate(spec_of("game_mode"), "", value)) == "tweak.invalid_value"


def test_absent_value_is_allowed_only_when_restoring():
    validate(spec_of("hags"), "", None, restoring=True)


def test_range_rejects_bool_disguised_as_int():
    assert codes(lambda: validate(spec_of("gpu_power_limit"), "", True)) == "tweak.invalid_value"


def test_range_enforces_static_bounds():
    validate(spec_of("gpu_power_limit"), "", 150)
    assert codes(lambda: validate(spec_of("gpu_power_limit"), "", 5)) == "tweak.out_of_range"


def test_choice_accepts_known_or_guid_shaped_plan():
    validate(spec_of("power_plan"), "", HIGH_PLAN)
    validate(spec_of("power_plan"), "", "e9a42b02-d5df-448d-aa00-03f14749eb61")
    assert codes(lambda: validate(spec_of("power_plan"), "", "turbo; del")) == "tweak.invalid_value"


def test_priority_never_allows_realtime():
    spec = spec_of("process_priority")
    validate(spec, "llama-server.exe", "high")
    assert codes(lambda: validate(spec, "llama-server.exe", "realtime")) == "tweak.invalid_value"


@pytest.mark.parametrize("target", ["", "..\\evil.exe", "a b.exe", "cmd", "x" * 70 + ".exe"])
def test_priority_target_must_be_a_plain_exe_name(target):
    spec = spec_of("process_priority")
    assert codes(lambda: validate(spec, target, "high")) == "tweak.invalid_target"


def test_untargeted_tweak_rejects_a_target():
    assert codes(lambda: validate(spec_of("game_mode"), "x", True)) == "tweak.invalid_target"


def test_startup_target_has_scope_and_name():
    spec = spec_of("startup_app")
    validate(spec, "user:Discord", False)
    assert codes(lambda: validate(spec, "Discord", False)) == "tweak.invalid_target"


def test_admin_depends_on_spec_and_scope():
    assert needs_admin(spec_of("hags"), "") is True
    assert needs_admin(spec_of("game_mode"), "") is False
    assert needs_admin(spec_of("startup_app"), "user:Discord") is False
    assert needs_admin(spec_of("startup_app"), "machine:OneDrive") is True
