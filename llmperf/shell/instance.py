"""ضمان نسخة واحدة من التطبيق عبر قفل ملف حصري (msvcrt على ويندوز)."""

from __future__ import annotations

import msvcrt
from pathlib import Path
from typing import IO


class SingleInstance:
    """يمسك القفل طوال عمر التطبيق؛ release يحرره صراحة عند الخروج."""

    def __init__(self, handle: IO[bytes]) -> None:
        self._handle: IO[bytes] | None = handle

    def release(self) -> None:
        if self._handle is None:
            return
        self._handle.seek(0)
        msvcrt.locking(self._handle.fileno(), msvcrt.LK_UNLCK, 1)
        self._handle.close()
        self._handle = None


def acquire_single_instance(lock_path: Path) -> SingleInstance | None:
    """يرجع None إن كانت نسخة أخرى تمسك القفل الآن."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    handle = lock_path.open("a+b")
    try:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        handle.close()
        return None
    return SingleInstance(handle)
