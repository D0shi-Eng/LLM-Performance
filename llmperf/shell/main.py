"""نقطة الدخول: نسخة واحدة، رمز جلسة جديد، خادم محلي، ثم النافذة."""

from __future__ import annotations

import argparse
import os
import secrets
import signal
import sys
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from llmperf.shell.instance import SingleInstance, acquire_single_instance
from llmperf.shell.paths import app_data_dir


@dataclass(frozen=True)
class Options:
    headless: bool
    port: int | None
    fake: bool
    install_shortcuts: bool = False


def parse_options(argv: Sequence[str], env: Mapping[str, str]) -> Options:
    parser = argparse.ArgumentParser(prog="llmperf", description="LLM Performance Studio")
    parser.add_argument("--headless", action="store_true", help="بلا نافذة (للاختبارات)")
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument(
        "--install-shortcuts", action="store_true", help="اختصار سطح المكتب وقائمة ابدأ"
    )
    args = parser.parse_args(list(argv))
    return Options(
        headless=args.headless,
        port=args.port,
        fake=env.get("LLMPERF_FAKE") == "1",
        install_shortcuts=args.install_shortcuts,
    )


def ensure_streams(log_dir: Path) -> Path | None:
    """pythonw يشغّل التطبيق بلا كونسول فتكون sys.stdout و sys.stderr فارغتين؛
    نوجّههما إلى ملف سجل حتى لا تنهار أي طباعة أو سجل لاحقًا."""
    if sys.stdout is not None and sys.stderr is not None:
        return None
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "llmperf.log"
    stream = log_path.open("a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or stream
    sys.stderr = sys.stderr or stream
    return log_path


def resolve_token(env: Mapping[str, str], fake: bool) -> str:
    """رمز ثابت من البيئة مسموح فقط في الوضع الوهمي؛ غير ذلك رمز عشوائي لكل تشغيل."""
    if fake and env.get("LLMPERF_TOKEN"):
        return env["LLMPERF_TOKEN"]
    return secrets.token_urlsafe(32)


def launch(options: Options, token: str) -> None:
    # استيراد متأخر: الاختبارات لا تحتاج تحميل uvicorn و pywebview
    from llmperf.shell.composition import build_app
    from llmperf.shell.server import BackgroundServer, find_free_port
    from llmperf.shell.tray_holder import TrayHolder

    port = options.port or find_free_port()
    tray = TrayHolder()
    server = BackgroundServer(build_app(options.fake, token, port, tray), port)
    server.start()
    try:
        if options.headless:
            print(f"LLMPERF_PORT={port}", flush=True)
            _wait_for_interrupt()
        else:
            from llmperf.shell.window import run_window

            run_window(f"http://127.0.0.1:{port}/", token, tray)
    finally:
        server.stop()


def _wait_for_interrupt() -> None:
    stop = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    while not stop.wait(0.5):
        pass


def main(
    argv: Sequence[str] | None = None,
    *,
    env: Mapping[str, str] | None = None,
    acquire: Callable[[Path], SingleInstance | None] = acquire_single_instance,
    launch: Callable[[Options, str], None] = launch,
    focus_existing: Callable[[], bool] | None = None,
) -> int:
    env = os.environ if env is None else env
    ensure_streams(app_data_dir() / "logs")
    options = parse_options(argv if argv is not None else sys.argv[1:], env)
    if options.install_shortcuts:
        from llmperf.shell.shortcuts import install_shortcuts

        for path in install_shortcuts():
            print(path)
        return 0
    instance = acquire(app_data_dir() / "app.lock")
    if instance is None:
        # نسخة أخرى تعمل: نُظهر نافذتها بدل فتح منفذ ونافذة ثانية
        if focus_existing is None:
            from llmperf.shell.focus import focus_existing_window as focus_existing
        focus_existing()
        return 0
    try:
        launch(options, resolve_token(env, options.fake))
    finally:
        instance.release()
    return 0
