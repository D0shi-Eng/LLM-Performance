"""إظهار نافذة النسخة العاملة عند محاولة تشغيل نسخة ثانية."""

from __future__ import annotations

import contextlib
from typing import Any

import pywintypes
import win32con
import win32gui

from llmperf.shell.window import WINDOW_TITLE


def focus_window(title: str, user32: Any = win32gui) -> bool:
    """يرجع True إن وُجدت النافذة؛ رفض ويندوز لسحب التركيز لا يُعد فشلًا."""
    hwnd = user32.FindWindow(None, title)
    if not hwnd:
        return False
    # النافذة قد تكون مصغّرة أو مخفية في شريط المهام
    command = win32con.SW_RESTORE if user32.IsIconic(hwnd) else win32con.SW_SHOW
    user32.ShowWindow(hwnd, command)
    with contextlib.suppress(OSError, pywintypes.error):
        user32.SetForegroundWindow(hwnd)
    return True


def focus_existing_window() -> bool:
    return focus_window(WINDOW_TITLE)
