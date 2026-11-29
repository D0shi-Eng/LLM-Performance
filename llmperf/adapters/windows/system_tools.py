"""أدوات ويندوز بمسارات مطلقة من System32، وبيئة PowerShell لا تحمّل وحدات المستخدم.

تشغيل "powershell" أو "schtasks" بالاسم يجعل ويندوز يبحث في مجلد البرنامج ومجلد العمل
أولًا؛ ملف بنفس الاسم يزرعه برنامج آخر هناك كان سيعمل بصلاحيات المساعد المرفوع.
كذلك PSModulePath يبدأ بمجلد المستخدم، فوحدة مزروعة باسم وحدة نظام تُحمَّل بدلًا منها.
"""

from __future__ import annotations

import ctypes
import os
from collections.abc import Mapping
from pathlib import Path

_MAX_PATH = 260
# الأدوات الوحيدة التي تستدعيها الأداة؛ أي اسم آخر يُرفض
_TOOLS = ("schtasks", "powercfg")


def system_dir() -> Path:
    """System32 من واجهة ويندوز مباشرة، لا من SystemRoot الذي قد يغيّره المستخدم."""
    buffer = ctypes.create_unicode_buffer(_MAX_PATH)
    length = ctypes.windll.kernel32.GetSystemDirectoryW(buffer, _MAX_PATH)
    if not 0 < length < _MAX_PATH:
        raise OSError("GetSystemDirectoryW failed")
    return Path(buffer.value)


def tool(name: str) -> str:
    if name not in _TOOLS:
        raise ValueError(name)
    return str(system_dir() / f"{name}.exe")


def powershell_exe() -> str:
    return str(system_dir() / "WindowsPowerShell" / "v1.0" / "powershell.exe")


def system_modules() -> str:
    return str(system_dir() / "WindowsPowerShell" / "v1.0" / "Modules")


def powershell_env(extra: Mapping[str, str] | None = None) -> dict[str, str]:
    """نسخة من البيئة الحالية بوحدات النظام فقط، مع متغيرات إضافية للسكربت."""
    return {**os.environ, **(extra or {}), "PSModulePath": system_modules()}


def powershell_argv(script: str) -> list[str]:
    return [powershell_exe(), "-NoProfile", "-NonInteractive", "-Command", script]
