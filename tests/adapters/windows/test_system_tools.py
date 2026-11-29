"""أدوات النظام بمسارات مطلقة من System32، وPowerShell لا يحمّل وحدات من مجلدات المستخدم."""

import ctypes
from pathlib import Path

from llmperf.adapters.windows import system_tools


def _real_system_dir() -> Path:
    buffer = ctypes.create_unicode_buffer(260)
    ctypes.windll.kernel32.GetSystemDirectoryW(buffer, 260)
    return Path(buffer.value)


def test_system_dir_comes_from_windows_not_environment(monkeypatch, tmp_path):
    # متغير بيئة يتحكم به المستخدم لا يغيّر مكان أدوات النظام
    monkeypatch.setenv("SystemRoot", str(tmp_path))
    monkeypatch.setenv("windir", str(tmp_path))
    assert system_tools.system_dir() == _real_system_dir()


def test_tools_are_absolute_existing_system_binaries():
    for name in ("schtasks", "powercfg"):
        path = Path(system_tools.tool(name))
        assert path.is_absolute()
        assert path.parent == _real_system_dir()
        assert path.name.lower() == f"{name}.exe"
        assert path.is_file()
    powershell = Path(system_tools.powershell_exe())
    assert powershell.is_absolute() and powershell.is_file()
    assert powershell.parent == _real_system_dir() / "WindowsPowerShell" / "v1.0"


def test_unknown_tool_is_refused():
    try:
        system_tools.tool("cmd /c calc")
    except ValueError:
        return
    raise AssertionError("unknown tool accepted")


def test_powershell_env_loads_system_modules_only(monkeypatch):
    monkeypatch.setenv("PSModulePath", r"C:\Users\evil\Documents\WindowsPowerShell\Modules")
    monkeypatch.setenv("LLMPERF_KEEP", "1")
    env = system_tools.powershell_env({"LLMPERF_SIGNED_FILE": "x"})
    assert env["PSModulePath"] == str(_real_system_dir() / "WindowsPowerShell" / "v1.0" / "Modules")
    assert env["LLMPERF_KEEP"] == "1"
    assert env["LLMPERF_SIGNED_FILE"] == "x"


def test_powershell_argv_is_fixed_and_noninteractive():
    argv = system_tools.powershell_argv("Get-Date")
    assert argv[0] == system_tools.powershell_exe()
    assert argv[1:] == ["-NoProfile", "-NonInteractive", "-Command", "Get-Date"]
