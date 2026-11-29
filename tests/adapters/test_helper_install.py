"""تثبيت المساعد في مجلد محمي: نسخة كاملة من بايثون والحزمة لا يكتبها إلا المدير.

قبل هذا كانت المهمة المرفوعة تشغّل pythonw من .venv وكود المشروع، وكلاهما يكتبه
المستخدم؛ أي برنامج بصلاحيات عادية كان يستطيع تعديل الكود ثم تشغيل المهمة بلا UAC.
"""

import ctypes
import subprocess
import sys
import sysconfig
from pathlib import Path

import pytest

import llmperf
from llmperf.adapters.helper import install
from llmperf.adapters.helper.task import parse_task_command, task_is_current


def _program_files() -> Path:
    buffer = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, 0x26, None, 0, buffer)
    return Path(buffer.value)


def fake_tree(tmp_path: Path) -> tuple[Path, Path, Path]:
    base = tmp_path / "base"
    for rel in (
        "pythonw.exe",
        "python313.dll",
        "DLLs/_ctypes.pyd",
        "Lib/os.py",
        "Lib/json/__init__.py",
        "Lib/test/test_big.py",
        "Lib/site-packages/stray.py",
        "Lib/__pycache__/os.cpython-313.pyc",
        "tcl/tk.tcl",
        "include/Python.h",
    ):
        (base / rel).parent.mkdir(parents=True, exist_ok=True)
        (base / rel).write_text("x")
    site = tmp_path / "site"
    for rel in (
        "psutil/__init__.py",
        "pynvml.py",
        "win32/win32pipe.pyd",
        "win32/lib/pywin32_bootstrap.py",
        "pywin32_system32/pywintypes313.dll",
        "pywin32.pth",
        "fastapi/__init__.py",
        "_editable_impl_llmperf.pth",
    ):
        (site / rel).parent.mkdir(parents=True, exist_ok=True)
        (site / rel).write_text("x")
    package = tmp_path / "src" / "llmperf"
    for rel in ("__init__.py", "helper/__main__.py", "helper/__pycache__/x.pyc"):
        (package / rel).parent.mkdir(parents=True, exist_ok=True)
        (package / rel).write_text("x")
    return base, site, package


def test_home_is_under_program_files_not_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    assert install.helper_home() == _program_files() / "LLMPerf" / "Helper"


def test_stage_copies_runtime_and_only_the_helper_dependencies(tmp_path):
    base, site, package = fake_tree(tmp_path)
    home = tmp_path / "home"
    pythonw = install.stage_helper(home, base, site, package)
    runtime = home / "runtime"
    assert pythonw == runtime / "pythonw.exe"
    assert (runtime / "python313.dll").is_file()
    assert (runtime / "DLLs" / "_ctypes.pyd").is_file()
    assert (runtime / "Lib" / "json" / "__init__.py").is_file()
    sp = runtime / "Lib" / "site-packages"
    for rel in ("psutil/__init__.py", "pynvml.py", "win32/win32pipe.pyd", "pywin32.pth"):
        assert (sp / rel).is_file(), rel
    assert (sp / "pywin32_system32" / "pywintypes313.dll").is_file()
    assert (sp / "llmperf" / "helper" / "__main__.py").is_file()
    # لا شيء غير لازم: لا خادم الواجهة، ولا ملف يعيد المسار لمجلد المشروع، ولا اختبارات
    assert not (sp / "fastapi").exists()
    assert not (sp / "_editable_impl_llmperf.pth").exists()
    assert not (sp / "stray.py").exists()
    assert not (runtime / "Lib" / "test").exists()
    assert not (runtime / "tcl").exists() and not (runtime / "include").exists()
    assert not list(runtime.rglob("__pycache__"))


def test_restage_replaces_previous_content(tmp_path):
    base, site, package = fake_tree(tmp_path)
    home = tmp_path / "home"
    install.stage_helper(home, base, site, package)
    leftover = home / "runtime" / "Lib" / "site-packages" / "planted.py"
    leftover.write_text("evil")
    install.stage_helper(home, base, site, package)
    assert not leftover.exists()
    assert (home / "logs").is_dir() and (home / "captures").is_dir()


def test_acl_allows_users_read_execute_only(tmp_path):
    calls = []
    assert install.harden_acl(tmp_path, lambda argv: calls.append(argv) or 0)
    argv = calls[0]
    assert Path(argv[0]).name.lower() == "icacls.exe" and Path(argv[0]).is_absolute()
    assert argv[1] == str(tmp_path)
    assert "/inheritance:r" in argv
    grants = " ".join(argv)
    assert "*S-1-5-18:(OI)(CI)F" in grants
    assert "*S-1-5-32-544:(OI)(CI)F" in grants
    assert "*S-1-5-32-545:(OI)(CI)RX" in grants
    assert "*S-1-5-11" not in grants
    # /T كان يزيل الوراثة من كل ملف فيتركه بلا صلاحيات
    assert "/T" not in argv


def test_protected_runtime_check(tmp_path):
    home = tmp_path / "home"
    assert install.is_protected_runtime(home / "runtime" / "pythonw.exe", home)
    assert not install.is_protected_runtime(Path(r"C:\proj\.venv\Scripts\pythonw.exe"), home)
    assert not install.is_protected_runtime(home / "runtime" / ".." / ".." / "x.exe", home)


class Proc:
    def __init__(self, exe, raises=None, cmdline=None):
        self.info = {"exe": exe, "cmdline": cmdline}
        self.raises = raises
        self.terminated = False

    def terminate(self):
        if self.raises:
            raise self.raises
        self.terminated = True


def test_stop_helpers_only_touches_processes_from_home(tmp_path):
    home = tmp_path / "home"
    ours = Proc(str(home / "runtime" / "pythonw.exe"))
    other = Proc(r"C:\Windows\explorer.exe")
    gone = Proc(str(home / "runtime" / "pythonw.exe"), raises=ProcessLookupError())
    assert install.stop_helpers(home, [ours, other, gone, Proc(None)]) == 1
    assert ours.terminated and not other.terminated


def test_stop_helpers_also_stops_a_legacy_helper_from_the_project(tmp_path):
    legacy = Proc(
        r"C:\proj\.venv\Scripts\pythonw.exe",
        cmdline=["pythonw.exe", "-m", "llmperf.helper", "--serve"],
    )
    app = Proc(r"C:\proj\.venv\Scripts\pythonw.exe", cmdline=["pythonw.exe", "-m", "llmperf"])
    installer = Proc(
        r"C:\proj\.venv\Scripts\pythonw.exe",
        cmdline=["pythonw.exe", "-m", "llmperf.helper", "--install"],
    )
    assert install.stop_helpers(tmp_path / "home", [legacy, app, installer]) == 1
    assert legacy.terminated and not app.terminated and not installer.terminated


TASK = """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.4" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <Actions Context="Author"><Exec>
    <Command>{command}</Command><Arguments>-I -B -m llmperf.helper --serve</Arguments>
  </Exec></Actions>
</Task>"""


def test_task_command_is_read_from_the_task_xml():
    xml = TASK.format(command=r"C:\Program Files\LLMPerf\Helper\runtime\pythonw.exe")
    assert parse_task_command(xml) == r"C:\Program Files\LLMPerf\Helper\runtime\pythonw.exe"
    assert parse_task_command("not xml") is None


def test_old_task_pointing_into_the_project_is_not_current():
    expected = Path(r"C:\Program Files\LLMPerf\Helper\runtime\pythonw.exe")
    old = TASK.format(command=r"C:\Dev6\proj\.venv\Scripts\pythonw.exe")
    assert not task_is_current(expected, lambda: old)
    assert task_is_current(expected, lambda: TASK.format(command=str(expected).upper()))
    assert not task_is_current(expected, lambda: None)


@pytest.mark.skipif(not hasattr(sys, "base_prefix"), reason="needs a real interpreter")
def test_staged_runtime_really_imports_the_helper_in_isolated_mode(tmp_path):
    """تكامل حقيقي: النسخة المحمية تعمل وحدها بـ -I دون .venv ودون مجلد المشروع."""
    home = tmp_path / "home"
    install.stage_helper(
        home,
        Path(sys.base_prefix),
        Path(sysconfig.get_paths()["purelib"]),
        Path(llmperf.__file__).parent,
    )
    python = home / "runtime" / "python.exe"
    probe = (
        "import sys, llmperf.helper.__main__, win32pipe, psutil, pynvml; "
        "print(llmperf.__file__); print(any('.venv' in p for p in sys.path))"
    )
    result = subprocess.run(
        [str(python), "-I", "-B", "-c", probe],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=tmp_path,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    location, venv_on_path = result.stdout.split()
    assert Path(location).is_relative_to(home)
    assert venv_on_path == "False"


def _aces(path: Path) -> dict[str, int]:
    import win32security

    sd = win32security.GetFileSecurity(str(path), win32security.DACL_SECURITY_INFORMATION)
    dacl = sd.GetSecurityDescriptorDacl()
    found: dict[str, int] = {}
    for i in range(dacl.GetAceCount() if dacl else 0):
        _, mask, sid = dacl.GetAce(i)
        name = win32security.ConvertSidToStringSid(sid)
        found[name] = found.get(name, 0) | mask
    return found


def test_real_acl_reaches_files_already_inside_the_folder(tmp_path):
    """تكامل حقيقي مع icacls: الملفات الموجودة قبل الضبط ترث الصلاحيات ولا تبقى بلا قائمة."""
    home = tmp_path / "home"
    (home / "runtime").mkdir(parents=True)
    exe = home / "runtime" / "pythonw.exe"
    exe.write_bytes(b"MZ")
    try:
        assert install.harden_acl(home)
        aces = _aces(exe)
        read_execute = 0x1200A9
        assert aces.get("S-1-5-32-545", 0) & read_execute == read_execute, aces
        assert aces.get("S-1-5-32-544", 0) & 0x1F01FF == 0x1F01FF, aces
        # المستخدمون لا يكتبون: لا FILE_WRITE_DATA ولا FILE_APPEND_DATA ولا DELETE
        assert aces.get("S-1-5-32-545", 0) & (0x2 | 0x4 | 0x10000) == 0, aces
    finally:
        subprocess.run(["icacls", str(home), "/reset", "/T", "/C", "/Q"], check=False)
