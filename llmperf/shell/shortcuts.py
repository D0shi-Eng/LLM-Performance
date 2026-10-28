"""اختصارات سطح المكتب وقائمة ابدأ: تشغيل بلا نافذة كونسول وبأيقونة التطبيق."""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from pathlib import Path

from llmperf.shell.icon import write_ico
from llmperf.shell.paths import app_data_dir

APP_NAME = "LLM Performance Studio"
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_CSIDL_DESKTOPDIRECTORY = 0x10
_MAX_PATH = 32768


def shortcut_script(lnk: Path, pythonw: Path, workdir: Path, icon: Path) -> str:
    """سكربت PowerShell يبني الاختصار عبر WScript.Shell؛ القيم بين علامتي اقتباس مفردة."""

    def quoted(value: Path | str) -> str:
        return "'" + str(value).replace("'", "''") + "'"

    return "\n".join(
        [
            f"$s = (New-Object -ComObject WScript.Shell).CreateShortcut({quoted(lnk)})",
            f"$s.TargetPath = {quoted(pythonw)}",
            "$s.Arguments = '-m llmperf'",
            f"$s.WorkingDirectory = {quoted(workdir)}",
            f"$s.IconLocation = {quoted(f'{icon},0')}",
            f"$s.Description = {quoted(APP_NAME)}",
            "$s.Save()",
        ]
    )


def install_shortcuts() -> list[Path]:
    icon = write_ico(app_data_dir() / "llmperf.ico")
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    targets = [desktop_dir() / f"{APP_NAME}.lnk", _start_menu() / f"{APP_NAME}.lnk"]
    for lnk in targets:
        lnk.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                shortcut_script(lnk, pythonw, _PROJECT_ROOT, icon),
            ],
            check=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    return targets


def desktop_dir() -> Path:
    """مسار سطح المكتب من واجهة ويندوز مباشرة (Unicode)، دون فك ترميز مخرجات أي أمر."""
    buffer = ctypes.create_unicode_buffer(_MAX_PATH)
    result = ctypes.windll.shell32.SHGetFolderPathW(None, _CSIDL_DESKTOPDIRECTORY, None, 0, buffer)
    if result != 0:
        raise OSError(f"SHGetFolderPathW failed: {result}")
    return Path(buffer.value)


def _start_menu() -> Path:
    return Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
