"""تشغيل llama-server داخل Windows Job Object.

الـJob مضبوط على KILL_ON_JOB_CLOSE: إن أُغلقت الأداة أو تعطلت، يُغلق ويندوز كل
العمليات التي شغّلتها، فلا تبقى عملية يتيمة تحجز ذاكرة كرت الشاشة.
"""

from __future__ import annotations

import subprocess
import threading
from collections.abc import Callable, Sequence
from typing import Protocol

import win32api
import win32con
import win32job

LogSink = Callable[[str], None]


class ManagedProcess(Protocol):
    @property
    def pid(self) -> int: ...

    def poll(self) -> int | None: ...

    def terminate_and_wait(self, timeout_s: float) -> int | None: ...


class _PopenProcess:
    def __init__(self, popen: subprocess.Popen[str]) -> None:
        self._popen = popen

    @property
    def pid(self) -> int:
        return self._popen.pid

    def poll(self) -> int | None:
        return self._popen.poll()

    def terminate_and_wait(self, timeout_s: float) -> int | None:
        # llama-server لا يحمل حالة تحتاج حفظًا، فالإنهاء المباشر آمن (Ruling R1)
        if self._popen.poll() is None:
            self._popen.terminate()
        try:
            return self._popen.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            self._popen.kill()
            return self._popen.wait(timeout=timeout_s)


class JobProcessLauncher:
    def __init__(self) -> None:
        self._job: object | None = _create_kill_on_close_job()

    def launch(self, argv: Sequence[str], log_sink: LogSink) -> ManagedProcess:
        popen = subprocess.Popen(
            list(argv),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        _assign_to_job(self._job, popen.pid)
        threading.Thread(
            target=_pump_lines, args=(popen, log_sink), name=f"llama-log-{popen.pid}", daemon=True
        ).start()
        return _PopenProcess(popen)

    def close(self) -> None:
        """إغلاق مقبض الـJob يُنهي كل العمليات التابعة له فورًا."""
        if self._job is not None:
            win32api.CloseHandle(self._job)
            self._job = None


def _create_kill_on_close_job() -> object:
    job = win32job.CreateJobObject(None, "")
    info = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
    info["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, info)
    return job


def _assign_to_job(job: object, pid: int) -> None:
    access = win32con.PROCESS_SET_QUOTA | win32con.PROCESS_TERMINATE
    handle = win32api.OpenProcess(access, False, pid)
    try:
        win32job.AssignProcessToJobObject(job, handle)
    finally:
        win32api.CloseHandle(handle)


def _pump_lines(popen: subprocess.Popen[str], log_sink: LogSink) -> None:
    assert popen.stdout is not None
    for line in popen.stdout:
        log_sink(line.rstrip("\r\n"))
