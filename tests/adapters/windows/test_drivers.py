import pytest

from llmperf.adapters.windows.process_priority import IFEO_PATH, ProcessPriorityDriver
from llmperf.adapters.windows.startup_apps import APPROVED_PATH, RUN_PATH, StartupAppsDriver
from llmperf.adapters.windows.toggles import GAME_MODE, HAGS, ToggleDriver
from llmperf.dev.memory_registry import MemoryRegistry
from llmperf.domain.tweaks import TweakError


def test_toggle_reads_absent_as_none_and_round_trips():
    registry = MemoryRegistry()
    driver = ToggleDriver(registry, HAGS)
    assert driver.read("") is None
    driver.write("", True)
    assert registry.read("HKLM", HAGS.path, "HwSchMode") == 2
    assert driver.read("") is True
    driver.write("", False)
    assert driver.read("") is False
    driver.write("", None)
    assert registry.read("HKLM", HAGS.path, "HwSchMode") is None


def test_game_mode_uses_current_user_hive():
    registry = MemoryRegistry()
    ToggleDriver(registry, GAME_MODE).write("", True)
    assert registry.read("HKCU", GAME_MODE.path, "AutoGameModeEnabled") == 1


@pytest.fixture
def startup_registry():
    return MemoryRegistry(
        {
            ("HKCU", RUN_PATH): {"Discord": "discord.exe --start"},
            ("HKLM", RUN_PATH): {"OneDrive": "onedrive.exe"},
            ("HKCU", APPROVED_PATH): {"Discord": bytes([3]) + bytes(11)},
        }
    )


def test_startup_lists_both_scopes(startup_registry):
    assert StartupAppsDriver(startup_registry).targets() == ["user:Discord", "machine:OneDrive"]


def test_startup_state_follows_approved_flag(startup_registry):
    driver = StartupAppsDriver(startup_registry)
    assert driver.read("user:Discord") is False
    assert driver.read("machine:OneDrive") is True
    driver.write("machine:OneDrive", False)
    assert driver.read("machine:OneDrive") is False
    assert driver.command("user:Discord") == "discord.exe --start"


def test_startup_never_touches_the_run_entry(startup_registry):
    StartupAppsDriver(startup_registry).write("user:Discord", True)
    assert startup_registry.values("HKCU", RUN_PATH) == {"Discord": "discord.exe --start"}


def test_startup_refuses_entries_that_do_not_exist(startup_registry):
    with pytest.raises(TweakError) as info:
        StartupAppsDriver(startup_registry).write("user:Malware", True)
    assert info.value.code == "tweak.target_not_found"


def test_priority_rule_round_trip_and_listing():
    rule_path = f"{IFEO_PATH}\\game.exe\\PerfOptions"
    registry = MemoryRegistry({("HKLM", rule_path): {"CpuPriorityClass": 6}})
    driver = ProcessPriorityDriver(registry)
    assert driver.targets() == ["game.exe", "llama-server.exe"]
    assert driver.read("game.exe") == "above_normal"
    assert driver.read("llama-server.exe") is None
    driver.write("llama-server.exe", "high")
    server_path = f"{IFEO_PATH}\\llama-server.exe\\PerfOptions"
    assert registry.read("HKLM", server_path, "CpuPriorityClass") == 3
    driver.write("llama-server.exe", None)
    assert driver.read("llama-server.exe") is None
