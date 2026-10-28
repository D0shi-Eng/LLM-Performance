"""نافذة ويندوز (pywebview/WebView2) وأيقونة شريط المهام."""

from __future__ import annotations

import threading
from collections.abc import Callable

import pystray
import webview

from llmperf.shell.icon import draw_icon
from llmperf.shell.tray_holder import TrayHolder

WINDOW_TITLE = "LLM Performance Studio"


class JsApi:
    """الجسر الوحيد لتسليم رمز الجلسة للواجهة، بعيدًا عن الرابط والتخزين."""

    def __init__(self, token: str) -> None:
        self._token = token

    def get_token(self) -> str:
        return self._token


def _start_tray(on_open: Callable[[], None], on_quit: Callable[[], None]) -> pystray.Icon:
    icon = pystray.Icon(
        "llmperf",
        draw_icon(64),
        WINDOW_TITLE,
        menu=pystray.Menu(
            pystray.MenuItem("فتح / Open", lambda: on_open(), default=True),
            pystray.MenuItem("خروج / Quit", lambda: on_quit()),
        ),
    )
    threading.Thread(target=icon.run, name="llmperf-tray", daemon=True).start()
    return icon


def run_window(url: str, token: str, tray: TrayHolder) -> None:
    """يفتح النافذة ويحجب حتى تُغلق؛ إغلاق النافذة أو "خروج" من الأيقونة ينهي التطبيق."""
    window = webview.create_window(
        WINDOW_TITLE, url, js_api=JsApi(token), width=1280, height=800, min_size=(960, 640)
    )
    icon = _start_tray(on_open=window.show, on_quit=window.destroy)
    # المُشعِر الحراري يرسل تنبيهاته عبر هذه الأيقونة
    tray.icon = icon
    try:
        webview.start()
    finally:
        icon.stop()
