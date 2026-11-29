"""مكتبة النماذج: بحث، ملفات بتقدير ملاءمة، وتنزيل واحد في الخلفية ينتهي بملف إعدادات جاهز.

التنزيل في خيط منفصل لأن الملفات بالغيغابايت؛ الواجهة تسأل عن الحالة دوريًا.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal, Protocol

from llmperf.domain.library import (
    Fit,
    HubFile,
    HubModel,
    LibraryError,
    check_repo,
    fit_by_size,
    is_model_file,
)

_log = logging.getLogger(__name__)
MIN_QUERY, MAX_QUERY = 2, 80

Status = Literal["downloading", "done", "failed", "cancelled"]


class Hub(Protocol):
    def search(self, query: str, limit: int = 20) -> list[HubModel]: ...

    def files(self, repo: str) -> list[HubFile]: ...

    def download(
        self,
        repo: str,
        file: HubFile,
        dest: Path,
        progress: Callable[[int, int], None],
        cancel: threading.Event,
    ) -> None: ...


@dataclass(frozen=True)
class FileView:
    path: str
    size: int
    fit: Fit


@dataclass(frozen=True)
class DownloadState:
    repo: str
    path: str
    total: int
    done: int
    speed_bps: float
    status: Status
    error: str | None = None
    profile_id: str | None = None


@dataclass(frozen=True)
class LibraryDeps:
    hub: Hub
    models_dir: Callable[[], Path]
    totals_mb: Callable[[], tuple[int, int]]
    # ينشئ ملف إعدادات للنموذج المنزّل؛ None إن لم يُعرف مسار llama-server بعد
    create_profile: Callable[[Path, str], str | None]
    clock: Callable[[], float] = time.monotonic


class LibraryService:
    def __init__(self, deps: LibraryDeps) -> None:
        self._deps = deps
        self._lock = threading.Lock()
        self._state: DownloadState | None = None
        self._starting = False
        self._cancel = threading.Event()

    def search(self, query: object) -> list[HubModel]:
        if not isinstance(query, str) or not MIN_QUERY <= len(query.strip()) <= MAX_QUERY:
            raise LibraryError("library.invalid_query", min=MIN_QUERY, max=MAX_QUERY)
        return self._deps.hub.search(query.strip())

    def files(self, repo: object) -> list[FileView]:
        vram, ram = self._deps.totals_mb()
        return [
            FileView(item.path, item.size, fit_by_size(item.size, vram, ram))
            for item in self._model_files(check_repo(repo))
        ]

    def state(self) -> DownloadState | None:
        with self._lock:
            return self._state

    def start(self, repo: object, path: object) -> DownloadState:
        repo_id = check_repo(repo)
        # حجز الخانة تحت القفل قبل جلب القائمة: طلبان متزامنان لا يبدآن تنزيلين معًا
        with self._lock:
            if self._starting or (self._state is not None and self._state.status == "downloading"):
                raise LibraryError("library.busy")
            self._starting = True
        try:
            # الملف يجب أن يكون في قائمة المستودع نفسها: لا مسارات من خارجها
            file = next((f for f in self._model_files(repo_id) if f.path == path), None)
            if file is None:
                raise LibraryError("library.file_not_found")
            self._cancel = threading.Event()
            state = DownloadState(repo_id, file.path, file.size, 0, 0.0, "downloading")
            with self._lock:
                self._state = state
        finally:
            with self._lock:
                self._starting = False
        threading.Thread(target=self._download, args=(repo_id, file), daemon=True).start()
        return state

    def cancel(self) -> None:
        self._cancel.set()

    def _download(self, repo: str, file: HubFile) -> None:
        dest = self._deps.models_dir() / repo.replace("/", "__") / file.path.rsplit("/", 1)[-1]
        started = self._deps.clock()
        try:
            self._deps.hub.download(repo, file, dest, self._progress(started), self._cancel)
            profile_id = self._deps.create_profile(dest, file.path)
            self._update(status="done", done=file.size, profile_id=profile_id)
            _log.info("Downloaded %s/%s to %s (profile %s)", repo, file.path, dest, profile_id)
        except LibraryError as exc:
            status: Status = "cancelled" if exc.code == "library.cancelled" else "failed"
            self._update(status=status, error=None if status == "cancelled" else exc.code)
        except OSError as exc:
            # القرص امتلأ أو المجلد غير قابل للكتابة
            _log.warning("Download write failed: %s", exc)
            self._update(status="failed", error="library.disk_error")

    def _progress(self, started: float) -> Callable[[int, int], None]:
        def report(done: int, total: int) -> None:
            elapsed = max(self._deps.clock() - started, 1e-6)
            self._update(done=done, total=total or None, speed_bps=done / elapsed)

        return report

    def _update(self, **changes: object) -> None:
        with self._lock:
            if self._state is not None:
                values = {k: v for k, v in changes.items() if v is not None or k == "error"}
                self._state = replace(self._state, **values)  # type: ignore[arg-type]

    def _model_files(self, repo: str) -> list[HubFile]:
        return [f for f in self._deps.hub.files(repo) if is_model_file(f.path)]
