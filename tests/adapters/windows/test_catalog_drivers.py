import pytest

from llmperf.adapters.windows.drivers import build_drivers
from llmperf.adapters.windows.services import SERVICES_PATH, ServiceStartDriver
from llmperf.adapters.windows.toggles import REGISTRY_TOGGLES, ToggleDriver
from llmperf.dev.memory_registry import MemoryRegistry
from llmperf.domain.tweaks import CATALOG, TweakError


def test_every_catalog_entry_has_a_driver_and_nothing_extra():
    assert set(build_drivers(MemoryRegistry(), gpu_power=object(), power_plan=object())) == set(
        CATALOG
    )


@pytest.mark.parametrize("tweak_id", sorted(REGISTRY_TOGGLES))
def test_machine_wide_registry_toggles_always_need_admin(tweak_id):
    toggle = REGISTRY_TOGGLES[tweak_id]
    spec = CATALOG[tweak_id]
    assert spec.kind == "toggle"
    assert spec.requires_admin == (toggle.hive == "HKLM")


def test_policy_toggle_off_writes_value_and_on_deletes_it():
    registry = MemoryRegistry()
    toggle = REGISTRY_TOGGLES["telemetry"]
    driver = ToggleDriver(registry, toggle)
    assert driver.read("") is True
    driver.write("", False)
    assert registry.read("HKLM", toggle.path, "AllowTelemetry") == 0
    assert driver.read("") is False
    driver.write("", True)
    assert registry.read("HKLM", toggle.path, "AllowTelemetry") is None


def test_feature_toggle_with_delete_as_off():
    registry = MemoryRegistry()
    toggle = REGISTRY_TOGGLES["visual_effects_performance"]
    driver = ToggleDriver(registry, toggle)
    assert driver.read("") is False
    driver.write("", True)
    assert registry.read("HKCU", toggle.path, "VisualFXSetting") == 2
    driver.write("", False)
    assert registry.read("HKCU", toggle.path, "VisualFXSetting") is None


def test_unexpected_value_reads_as_off():
    toggle = REGISTRY_TOGGLES["hags"]
    registry = MemoryRegistry({("HKLM", toggle.path): {"HwSchMode": 0}})
    assert ToggleDriver(registry, toggle).read("") is False


def services_registry():
    return MemoryRegistry(
        {
            ("HKLM", f"{SERVICES_PATH}\\SysMain"): {"Start": 2},
            ("HKLM", f"{SERVICES_PATH}\\DiagTrack"): {"Start": 4},
            ("HKLM", f"{SERVICES_PATH}\\WSearch"): {"Start": 1},
        }
    )


def test_services_listed_only_when_known_and_editable():
    assert ServiceStartDriver(services_registry()).targets() == ["DiagTrack", "SysMain"]


def test_service_start_round_trip():
    registry = services_registry()
    driver = ServiceStartDriver(registry)
    assert driver.read("SysMain") == "automatic"
    driver.write("SysMain", "manual")
    assert registry.read("HKLM", f"{SERVICES_PATH}\\SysMain", "Start") == 3


@pytest.mark.parametrize(
    ("target", "value"), [("SysMain", None), ("WSearch", "manual"), ("Nope", "manual")]
)
def test_service_never_deletes_start_or_touches_system_services(target, value):
    registry = services_registry()
    with pytest.raises(TweakError):
        ServiceStartDriver(registry).write(target, value)
    assert registry.read("HKLM", f"{SERVICES_PATH}\\WSearch", "Start") == 1
    assert registry.read("HKLM", f"{SERVICES_PATH}\\SysMain", "Start") == 2
