"""نقطة دخول المساعد: --serve (من المهمة المجدولة)، أو --install/--uninstall (من نافذة UAC)."""

from __future__ import annotations

import argparse
import logging
import sys
import threading
from pathlib import Path

from llmperf.adapters.helper.pipe import current_user_sid, pipe_name, pipe_sddl, serve
from llmperf.adapters.helper.task import delete_task, register_task, task_xml
from llmperf.adapters.presentmon import FrameCapturer
from llmperf.adapters.windows.drivers import build_drivers
from llmperf.adapters.windows.registry import WinRegistry
from llmperf.adapters.windows.restore_point import create_restore_point
from llmperf.helper.dispatcher import Dispatcher
from llmperf.shell.paths import app_data_dir

# المساعد يغلق نفسه إن توقفت الأداة عن مراسلته
IDLE_TIMEOUT_S = 600
_PROJECT_ROOT = Path(__file__).resolve().parents[2]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="llmperf.helper")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--serve", action="store_true")
    group.add_argument("--install", action="store_true")
    group.add_argument("--uninstall", action="store_true")
    options = parser.parse_args(argv)
    _configure_logging()
    if options.install:
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        return 0 if register_task(task_xml(current_user_sid(), pythonw, _PROJECT_ROOT)) else 1
    if options.uninstall:
        return 0 if delete_task() else 1
    sid = current_user_sid()
    data = app_data_dir()
    capturer = FrameCapturer(data / "tools" / "presentmon", data / "captures")
    dispatcher = Dispatcher(build_drivers(WinRegistry()), create_restore_point, capturer.start)
    serve(pipe_name(sid), pipe_sddl(sid), dispatcher.handle, threading.Event(), IDLE_TIMEOUT_S)
    return 0


def _configure_logging() -> None:
    folder = app_data_dir() / "logs"
    folder.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=folder / "helper.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        encoding="utf-8",
    )


if __name__ == "__main__":
    raise SystemExit(main())
