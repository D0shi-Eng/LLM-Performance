"""نافذة ويندوز (pywebview/WebView2) وأيقونة شريط المهام."""

from __future__ import annotations

import threading
from collections.abc import Callable

import pystray
import webview
from PIL import Image, ImageDraw

from llmperf.shell.tray_holder import TrayHolder

WINDOW_TITLE = "LLM Performance Studio"


class JsApi:
    """الجسر الوحيد لتسليم رمز الجلسة للواجهة، بعيدًا عن الرابط والتخزين."""

    def __init__(self, token: str) -> None:
        self._token = token

    def get_token(self) -> str:
        return self._token


def _tray_icon_image() -> Image.Image:
    # أيقونة مرسومة برمجيًا: لا ملفات ثنائية في المستودع
    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((4, 4, 60, 60), radius=14, fill=(37, 99, 235, 255))
    for index, height in enumerate((18, 30, 42)):
        left = 14 + index * 13
        draw.rectangle((left, 50 - height, left + 9, 50), fill=(255, 255, 255, 255))
    return image


def _start_tray(on_open: Callable[[], None], on_quit: Callable[[], None]) -> pystray.Icon:
    icon = pystray.Icon(
        "llmperf",
        _tray_icon_image(),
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
