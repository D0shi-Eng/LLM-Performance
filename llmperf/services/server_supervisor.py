"""مشرف الخادم: يشغّل نموذجًا واحدًا كبيرًا فقط، ويراقبه حتى يتوقف.

قبل أي تشغيل تمر خمس بوابات بالترتيب: لا خادم مملوك يعمل ← لا خادم خارجي ←
المنفذ حر ← مستشعر الحرارة يعمل ← الذاكرة تكفي. أي رفض يحمل رمزًا ومعاملات
تترجمها الواجهة، ولا يلمس أي عملية لم تشغّلها الأداة.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from enum import StrEnum

from llmperf.domain.ports import ManagedProcess, ProbeTarget, ProcessLauncher
from llmperf.domain.profile import ModelProfile, build_argv
from llmperf.domain.telemetry import Ownership, ServerStatus
from llmperf.services.log_buffer import LogBuffer

_log = logging.getLogger(__name__)

STOP_TIMEOUT_S = 10.0
HEALTH_POLL_S = 0.5
WATCH_POLL_S = 1.0
LOG_TAIL_LINES = 200
_OOM_MARKERS = ("out of memory", "cudamalloc failed")


class SupervisorState(StrEnum):
    STOPPED = "stopped"
    STARTING = "starting"
    LOADING = "loading"
    READY = "ready"
    STOPPING = "stopping"
    ERROR = "error"


_ACTIVE = {
    SupervisorState.STARTING,
    SupervisorState.LOADING,
    SupervisorState.READY,
    SupervisorState.STOPPING,
}


@dataclass(frozen=True)
class SupervisorSnapshot:
    state: SupervisorState
    profile_id: str | None = None
    version: int | None = None
    pid: int | None = None
    error_code: str | None = None
    error_params: dict[str, object] = field(default_factory=dict)
    log_tail: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class FitResult:
    fits: bool
    need_mb: int
    free_mb: int


class StartRefused(Exception):
    def __init__(self, code: str, **params: object) -> None:
        super().__init__(code)
        self.code = code
        self.params = params


@dataclass(frozen=True)
class SupervisorDeps:
    launcher: ProcessLauncher
    find_external: Callable[[set[int]], Sequence[object]]
    port_owner: Callable[[int], str | None]
    health: Callable[[str], Awaitable[ServerStatus]]
    probe: ProbeTarget
    logs: LogBuffer
    fit_check: Callable[[ModelProfile], FitResult]
    sensor_ok: Callable[[], bool]
    allow_without_sensor: Callable[[], bool]
    thermal_ok: Callable[[], bool] = lambda: True
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep
    now: Callable[[], float] = time.monotonic


class ServerSupervisor:
    def __init__(self, deps: SupervisorDeps) -> None:
        self._deps = deps
        self._lock = asyncio.Lock()
        self._snapshot = SupervisorSnapshot(SupervisorState.STOPPED)
        self._process: ManagedProcess | None = None
        self._profile: ModelProfile | None = None
        self._watcher: asyncio.Task[None] | None = None
        self._subscribers: set[asyncio.Queue[SupervisorSnapshot]] = set()

    def snapshot(self) -> SupervisorSnapshot:
        return self._snapshot

    def owned_pid(self) -> int | None:
        return self._process.pid if self._process else None

    def subscribe(self) -> asyncio.Queue[SupervisorSnapshot]:
        queue: asyncio.Queue[SupervisorSnapshot] = asyncio.Queue(maxsize=50)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[SupervisorSnapshot]) -> None:
        self._subscribers.discard(queue)

    async def start(self, profile: ModelProfile) -> SupervisorSnapshot:
        # القفل يحمي البوابات والتشغيل فقط؛ انتظار الجاهزية خارجه حتى يبقى الإيقاف ممكنًا
        async with self._lock:
            self.preflight(profile)
            self._profile = profile
            _log.info("Starting %s v%s on port %s", profile.id, profile.version, profile.port)
            self._set(SupervisorState.STARTING)
            try:
                process = self._deps.launcher.launch(build_argv(profile), self._deps.logs.append)
            except OSError as exc:
                # مسار خاطئ أو فشل ربط العملية بالـJob: الحالة تصبح خطأ ولا تبقى عالقة
                return self._fail("server.launch_failed", reason=str(exc))
            self._process = process
            self._set(SupervisorState.LOADING)
        return await self._wait_until_ready(profile, process)

    async def stop(self) -> SupervisorSnapshot:
        async with self._lock:
            if self._process is None:
                return self._snapshot
            self._set(SupervisorState.STOPPING)
            await self._cancel_watcher()
            process, self._process = self._process, None
            try:
                await asyncio.to_thread(process.terminate_and_wait, STOP_TIMEOUT_S)
            except Exception as exc:
                # العملية لم تُنهَ؛ الـJob Object سيقتلها عند إغلاق الأداة، والمشرف لا يبقى عالقًا
                _log.exception("Stopping the server failed")
                self._deps.probe.reset()
                self._set(
                    SupervisorState.ERROR,
                    error_code="server.stop_failed",
                    error_params={"reason": str(exc)},
                )
                return self._snapshot
            self._deps.probe.reset()
            _log.info("Server %s stopped", self._profile.id if self._profile else "?")
            self._profile = None
            self._set(SupervisorState.STOPPED)
            return self._snapshot

    def preflight(self, profile: ModelProfile) -> None:
        """البوابات الخمس؛ ترفع StartRefused دون أن تشغّل شيئًا."""
        deps = self._deps
        if self._snapshot.state in _ACTIVE:
            raise StartRefused("server.already_running", id=self._snapshot.profile_id)
        if deps.find_external(set()):
            raise StartRefused("server.busy_external")
        owner = deps.port_owner(profile.port)
        if owner is not None:
            raise StartRefused("server.port_in_use", port=profile.port, owner=owner)
        if not deps.sensor_ok() and not deps.allow_without_sensor():
            raise StartRefused("thermal.sensor_unavailable")
        if not deps.thermal_ok():
            raise StartRefused("thermal.not_recovered")
        fit = deps.fit_check(profile)
        if not fit.fits:
            raise StartRefused("vram.insufficient", need_mb=fit.need_mb, free_mb=fit.free_mb)

    async def _wait_until_ready(
        self, profile: ModelProfile, process: ManagedProcess
    ) -> SupervisorSnapshot:
        deadline = self._deps.now() + profile.load_timeout_s
        while self._deps.now() < deadline:
            if self._process is not process:
                # أوقفه المستخدم أو الحماية الحرارية أثناء التحميل
                return self._snapshot
            if process.poll() is not None:
                return self._fail("server.crashed")
            if await self._deps.health(profile.base_url) is ServerStatus.READY:
                if self._process is not process:
                    return self._snapshot
                self._deps.probe.target(profile.base_url, Ownership.OWNED)
                _log.info("Server %s is ready at %s", profile.id, profile.base_url)
                self._set(SupervisorState.READY)
                self._watcher = asyncio.create_task(self._watch_exit())
                return self._snapshot
            await self._deps.sleep(HEALTH_POLL_S)
        if self._process is not process:
            return self._snapshot
        await asyncio.to_thread(process.terminate_and_wait, STOP_TIMEOUT_S)
        return self._fail("server.load_timeout", seconds=profile.load_timeout_s)

    async def _watch_exit(self) -> None:
        """يكتشف توقف الخادم المفاجئ بعد جاهزيته (تعطل أو نفاد ذاكرة أثناء التوليد)."""
        while self._process is not None and self._process.poll() is None:
            await self._deps.sleep(WATCH_POLL_S)
        if self._process is not None and self._snapshot.state is SupervisorState.READY:
            self._watcher = None
            self._fail("server.crashed")

    async def _cancel_watcher(self) -> None:
        if self._watcher is not None:
            self._watcher.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._watcher
            self._watcher = None

    def _fail(self, code: str, **params: object) -> SupervisorSnapshot:
        tail = self._deps.logs.tail(LOG_TAIL_LINES)
        if any(marker in line.lower() for line in tail for marker in _OOM_MARKERS):
            code = "vram.out_of_memory"
        exit_code = self._process.poll() if self._process else None
        _log.warning("Server failed: %s (exit=%s)", code, exit_code)
        self._process = None
        self._deps.probe.reset()
        self._set(SupervisorState.ERROR, error_code=code, error_params=params, log_tail=tail)
        return self._snapshot

    def _set(
        self,
        state: SupervisorState,
        error_code: str | None = None,
        error_params: dict[str, object] | None = None,
        log_tail: list[str] | None = None,
    ) -> None:
        profile = self._profile if state is not SupervisorState.STOPPED else None
        self._snapshot = SupervisorSnapshot(
            state=state,
            profile_id=profile.id if profile else None,
            version=profile.version if profile else None,
            pid=self._process.pid if self._process else None,
            error_code=error_code,
            error_params=error_params or {},
            log_tail=log_tail or [],
        )
        for queue in self._subscribers:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(self._snapshot)
