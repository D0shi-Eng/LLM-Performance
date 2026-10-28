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


def parse_options(argv: Sequence[str], env: Mapping[str, str]) -> Options:
    parser = argparse.ArgumentParser(prog="llmperf", description="LLM Performance Studio")
    parser.add_argument("--headless", action="store_true", help="بلا نافذة (للاختبارات)")
    parser.add_argument("--port", type=int, default=None)
    args = parser.parse_args(list(argv))
    return Options(headless=args.headless, port=args.port, fake=env.get("LLMPERF_FAKE") == "1")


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
) -> int:
    env = os.environ if env is None else env
    options = parse_options(argv if argv is not None else sys.argv[1:], env)
    instance = acquire(app_data_dir() / "app.lock")
    if instance is None:
        # نسخة أخرى تعمل: نخرج بهدوء بدل فتح منفذ ونافذة ثانية
        return 0
    try:
        launch(options, resolve_token(env, options.fake))
    finally:
        instance.release()
    return 0
