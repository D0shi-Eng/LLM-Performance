"""نقطة دخول المساعد: يعمل من المجلد المحمي فقط، والتثبيت يبني النسخة المحمية قبل تسجيل المهمة."""

from pathlib import Path

from llmperf.helper import __main__ as entry


def test_serve_refuses_outside_the_protected_folder(monkeypatch, tmp_path):
    served = []
    monkeypatch.setattr(entry, "helper_home", lambda: tmp_path / "home")
    monkeypatch.setattr(entry, "_configure_logging", lambda folder: None)
    monkeypatch.setattr(entry, "serve", lambda *a, **k: served.append(a))
    monkeypatch.setattr(entry.sys, "executable", r"C:\proj\.venv\Scripts\pythonw.exe")
    assert entry.main(["--serve"]) == entry.EXIT_UNPROTECTED
    assert served == []


def test_serve_runs_from_the_protected_runtime(monkeypatch, tmp_path):
    home = tmp_path / "home"
    served = []
    monkeypatch.setattr(entry, "helper_home", lambda: home)
    monkeypatch.setattr(entry, "_configure_logging", lambda folder: None)
    monkeypatch.setattr(entry, "current_user_sid", lambda: "S-1-5-21-7")
    monkeypatch.setattr(entry, "build_drivers", lambda registry: {})
    monkeypatch.setattr(entry, "WinRegistry", lambda: None)
    monkeypatch.setattr(entry, "serve", lambda name, sddl, *rest: served.append(name))
    monkeypatch.setattr(entry.sys, "executable", str(home / "runtime" / "pythonw.exe"))
    assert entry.main(["--serve"]) == 0
    assert served == [r"\\.\pipe\LLMPerfHelper-S-1-5-21-7"]


def test_install_stages_hardens_then_registers_the_protected_runtime(monkeypatch, tmp_path):
    home = tmp_path / "home"
    steps = []
    monkeypatch.setattr(entry, "helper_home", lambda: home)
    monkeypatch.setattr(entry, "_configure_logging", lambda folder: None)
    monkeypatch.setattr(entry, "current_user_sid", lambda: "S-1-5-21-7")
    monkeypatch.setattr(entry, "stop_helpers", lambda h: steps.append("stop"))
    monkeypatch.setattr(
        entry,
        "stage_helper",
        lambda h, *rest: steps.append("stage") or h / "runtime" / "pythonw.exe",
    )
    monkeypatch.setattr(entry, "harden_acl", lambda h: steps.append("acl") or True)

    def register(xml):
        steps.append("register")
        assert str(home / "runtime" / "pythonw.exe") in xml
        assert ".venv" not in xml
        return True

    monkeypatch.setattr(entry, "register_task", register)
    assert entry.main(["--install"]) == 0
    assert steps == ["stop", "stage", "acl", "register"]


def test_install_does_not_register_when_permissions_cannot_be_hardened(monkeypatch, tmp_path):
    registered = []
    monkeypatch.setattr(entry, "helper_home", lambda: tmp_path / "home")
    monkeypatch.setattr(entry, "_configure_logging", lambda folder: None)
    monkeypatch.setattr(entry, "current_user_sid", lambda: "S-1")
    monkeypatch.setattr(entry, "stop_helpers", lambda h: 0)
    monkeypatch.setattr(entry, "stage_helper", lambda h, *rest: Path("p.exe"))
    monkeypatch.setattr(entry, "harden_acl", lambda h: False)
    monkeypatch.setattr(entry, "register_task", registered.append)
    assert entry.main(["--install"]) == 1
    assert registered == []


def test_uninstall_removes_task_and_protected_folder(monkeypatch, tmp_path):
    steps = []
    monkeypatch.setattr(entry, "helper_home", lambda: tmp_path / "home")
    monkeypatch.setattr(entry, "_configure_logging", lambda folder: None)
    monkeypatch.setattr(entry, "delete_task", lambda: steps.append("task") or True)
    monkeypatch.setattr(entry, "stop_helpers", lambda h: steps.append("stop"))
    monkeypatch.setattr(entry, "remove_home", lambda h: steps.append("remove"))
    assert entry.main(["--uninstall"]) == 0
    assert steps == ["task", "stop", "remove"]
