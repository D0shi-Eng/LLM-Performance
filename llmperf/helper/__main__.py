"""نقطة دخول المساعد: --serve (من المهمة المجدولة)، أو --install/--uninstall (من نافذة UAC).

المساعد يعمل بأعلى صلاحيات، لذلك:
- التثبيت ينسخ المفسّر والكود إلى مجلد محمي في Program Files ويسجّل المهمة عليه.
- --serve يرفض العمل إن لم يكن المفسّر هو نسخة المجلد المحمي، فمهمة قديمة تشير
  لمجلد المشروع (الذي يكتبه المستخدم) لا تخدم أي طلب.
- السجلات والالتقاطات تُكتب داخل المجلد المحمي فقط، لا في مجلدات المستخدم.
"""

from __future__ import annotations

import argparse
import logging
import sys
import sysconfig
import threading
from pathlib import Path

from llmperf.adapters.helper.install import (
    harden_acl,
    helper_home,
    is_protected_runtime,
    remove_home,
    stage_helper,
    stop_helpers,
)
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
EXIT_UNPROTECTED = 2
_PACKAGE_DIR = Path(__file__).resolve().parents[1]

_log = logging.getLogger(__name__)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="llmperf.helper")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--serve", action="store_true")
    group.add_argument("--install", action="store_true")
    group.add_argument("--uninstall", action="store_true")
    options = parser.parse_args(argv)
    home = helper_home()
    if options.install:
        _configure_logging(home.with_name("Helper.logs"))
        return _install(home)
    if options.uninstall:
        _configure_logging(home.with_name("Helper.logs"))
        return _uninstall(home)
    _configure_logging(home / "logs")
    if not is_protected_runtime(Path(sys.executable), home):
        _log.error("Refusing to serve from an unprotected interpreter: %s", sys.executable)
        return EXIT_UNPROTECTED
    sid = current_user_sid()
    # مصدر PresentMon في مجلد المستخدم؛ يُنسخ للمجلد المحمي ويُفحص توقيعه قبل كل تشغيل
    capturer = FrameCapturer(
        app_data_dir() / "tools" / "presentmon",
        home / "captures",
        protected_tools=home / "tools",
    )
    dispatcher = Dispatcher(build_drivers(WinRegistry()), create_restore_point, capturer.start)
    serve(pipe_name(sid), pipe_sddl(sid), dispatcher.handle, threading.Event(), IDLE_TIMEOUT_S)
    return 0


def _install(home: Path) -> int:
    stop_helpers(home)
    pythonw = stage_helper(
        home,
        Path(sys.base_prefix),
        Path(sysconfig.get_paths()["purelib"]),
        _PACKAGE_DIR,
    )
    if not harden_acl(home):
        _log.error("Could not restrict permissions on %s; task not registered", home)
        return 1
    ok = register_task(task_xml(current_user_sid(), pythonw, home))
    _log.info("Helper installed at %s (task registered: %s)", home, ok)
    return 0 if ok else 1


def _uninstall(home: Path) -> int:
    ok = delete_task()
    stop_helpers(home)
    remove_home(home)
    _log.info("Helper removed (task deleted: %s)", ok)
    return 0 if ok else 1


def _configure_logging(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=folder / "helper.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        encoding="utf-8",
    )


if __name__ == "__main__":
    raise SystemExit(main())
