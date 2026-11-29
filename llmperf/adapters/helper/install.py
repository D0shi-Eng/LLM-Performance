"""تثبيت المساعد المرفوع في مجلد محمي داخل Program Files.

المهمة المجدولة تعمل بأعلى صلاحيات، فكل ملف تحمّله يجب ألا يكتبه إلا المدير. لذلك
ننسخ مفسّر بايثون وحزمة llmperf والاعتماديات الثلاث التي يحتاجها المساعد فقط إلى
%ProgramFiles%\\LLMPerf\\Helper، ونضبط صلاحياته صراحة: المدير والنظام كتابة،
والمستخدمون قراءة وتشغيل. المساعد يرفض العمل من أي مكان آخر.
"""

from __future__ import annotations

import contextlib
import ctypes
import shutil
import subprocess
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

import psutil

from llmperf.adapters.windows.system_tools import system_dir

_CSIDL_PROGRAM_FILES = 0x26
_MAX_PATH = 260
# ما يستورده المساعد من خارج المكتبة القياسية (مقيس فعليًا من sys.modules)
_DEPENDENCIES = ("psutil", "pynvml.py", "win32", "pywin32_system32", "pywin32.pth")
# مجلدات المفسّر غير اللازمة للتشغيل: ترويسات البناء، Tk، واختبارات المكتبة القياسية
_RUNTIME_SKIP = {"include", "libs", "tcl", "doc", "scripts", "share"}
_LIB_SKIP = {"test", "idlelib", "tkinter", "turtledemo", "ensurepip", "site-packages"}
# SYSTEM والمديرون تحكم كامل، والمستخدمون قراءة وتشغيل فقط
_ACL_GRANTS = ("*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F", "*S-1-5-32-545:(OI)(CI)RX")

Runner = Callable[[Sequence[str]], int]


def helper_home() -> Path:
    """Program Files من واجهة ويندوز، لا من متغير ProgramFiles الذي يغيّره المستخدم."""
    buffer = ctypes.create_unicode_buffer(_MAX_PATH)
    result = ctypes.windll.shell32.SHGetFolderPathW(None, _CSIDL_PROGRAM_FILES, None, 0, buffer)
    if result != 0:
        raise OSError(f"SHGetFolderPathW failed: {result}")
    return Path(buffer.value) / "LLMPerf" / "Helper"


def helper_pythonw(home: Path) -> Path:
    return home / "runtime" / "pythonw.exe"


def is_protected_runtime(executable: Path, home: Path) -> bool:
    return Path(executable).resolve() == helper_pythonw(home).resolve()


def stage_helper(home: Path, base_prefix: Path, site_packages: Path, package_dir: Path) -> Path:
    """يبني نسخة جديدة كاملة ثم يستبدل القديمة؛ يرجع مسار pythonw المحمي."""
    staging = home.with_name(home.name + ".staging")
    _remove(staging)
    runtime = staging / "runtime"
    shutil.copytree(base_prefix, runtime, ignore=_runtime_filter(base_prefix))
    target = runtime / "Lib" / "site-packages"
    target.mkdir(parents=True, exist_ok=True)
    for name in _DEPENDENCIES:
        _copy(site_packages / name, target / name)
    _copy(package_dir, target / package_dir.name)
    for folder in ("logs", "captures", "tools"):
        (staging / folder).mkdir()
    _remove(home)
    staging.rename(home)
    return helper_pythonw(home)


def harden_acl(home: Path, run: Runner | None = None) -> bool:
    """صلاحيات صريحة على الجذر بلا وراثة من Program Files، والمحتوى يرثها منه.

    لا /T: تطبيق /inheritance:r على كل ملف يتركه بقائمة صلاحيات فارغة فلا يعمل أبدًا.
    """
    argv = [str(system_dir() / "icacls.exe"), str(home), "/inheritance:r"]
    for grant in _ACL_GRANTS:
        argv += ["/grant:r", grant]
    argv += ["/C", "/Q"]
    return (run or _run)(argv) == 0


def stop_helpers(home: Path, processes: Iterable[Any] | None = None) -> int:
    """يوقف كل نسخة مساعد عاملة: من المجلد المحمي، أو نسخة قديمة من مجلد المشروع.

    النسخة القديمة تحجز اسم الأنبوب وتبقى حية بنبضات الأداة، فلو بقيت لظلت هي من يخدم.
    """
    expected = helper_pythonw(home).resolve()
    stopped = 0
    for proc in psutil.process_iter(["exe", "cmdline"]) if processes is None else processes:
        exe = proc.info.get("exe")
        ours = bool(exe) and Path(exe).resolve() == expected
        if not ours and not _is_helper_command(proc.info.get("cmdline") or []):
            continue
        with contextlib.suppress(psutil.Error, ProcessLookupError, PermissionError):
            proc.terminate()
            stopped += 1
    return stopped


def _is_helper_command(cmdline: Sequence[str]) -> bool:
    args = list(cmdline)
    for index in range(len(args) - 1):
        if args[index] == "-m" and args[index + 1] == "llmperf.helper":
            return "--serve" in args[index + 2 :]
    return False


def remove_home(home: Path) -> None:
    _remove(home)


def _runtime_filter(base: Path) -> Callable[[str, list[str]], set[str]]:
    lib = (base / "Lib").resolve()

    def ignore(folder: str, names: list[str]) -> set[str]:
        here = Path(folder).resolve()
        skipped = {n for n in names if n == "__pycache__"}
        if here == base.resolve():
            skipped |= {n for n in names if n.lower() in _RUNTIME_SKIP}
        if here == lib:
            skipped |= {n for n in names if n.lower() in _LIB_SKIP}
        return skipped

    return ignore


def _copy(source: Path, target: Path) -> None:
    if source.is_dir():
        shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__"))
    else:
        shutil.copy2(source, target)


def _remove(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)


def _run(argv: Sequence[str]) -> int:
    result = subprocess.run(
        list(argv),
        capture_output=True,
        timeout=120,
        creationflags=subprocess.CREATE_NO_WINDOW,
        check=False,
    )
    return result.returncode
