"""Named Pipe آمن بين الأداة والمساعد: رسالة طلب واحدة ورسالة رد واحدة لكل اتصال.

واصف الأمان يمنح SYSTEM والمديرين والمستخدم الحالي فقط، ووسم السلامة Medium يسمح
للواجهة غير المرفوعة بالكتابة لأنبوب أنشأته عملية مرفوعة.
"""

from __future__ import annotations

import contextlib
import logging
import threading
import time
from collections.abc import Callable

import pywintypes
import win32api
import win32con
import win32event
import win32file
import win32pipe
import win32security

from llmperf.domain.helper_protocol import (
    MAX_MESSAGE,
    HelperRequest,
    HelperResponse,
    decode_response,
    encode_request,
)

_log = logging.getLogger(__name__)
_POLL_MS = 500
_IO_TIMEOUT_MS = 5000
_PIPE_CONNECTED = 535
# غير مُصدَّر في pywin32؛ القيمة من توثيق ويندوز
_FIRST_PIPE_INSTANCE = 0x00080000


def current_user_sid() -> str:
    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    sid = win32security.GetTokenInformation(token, win32security.TokenUser)[0]
    return win32security.ConvertSidToStringSid(sid)


def pipe_name(user_sid: str) -> str:
    # اسم لكل مستخدم حتى لا يتصل مستخدم آخر على نفس الجهاز بمساعد غيره
    return rf"\\.\pipe\LLMPerfHelper-{user_sid}"


def pipe_sddl(user_sid: str) -> str:
    return f"D:P(A;;GA;;;SY)(A;;GA;;;BA)(A;;GRGW;;;{user_sid})S:(ML;;NW;;;ME)"


def serve(
    name: str,
    sddl: str,
    handle: Callable[[bytes], bytes],
    stop: threading.Event,
    idle_timeout_s: float,
) -> None:
    """يخدم الطلبات حتى stop أو مرور idle_timeout_s بلا أي طلب."""
    attributes = win32security.SECURITY_ATTRIBUTES()
    attributes.SECURITY_DESCRIPTOR = (
        win32security.ConvertStringSecurityDescriptorToSecurityDescriptor(sddl, 1)
    )
    idle_ms = 0
    first = True
    while not stop.is_set() and idle_ms < idle_timeout_s * 1000:
        pipe = _create_instance(name, attributes, first)
        first = False
        try:
            if _wait_for_client(pipe, stop):
                idle_ms = 0
                _answer(pipe, handle)
            else:
                idle_ms += _POLL_MS
        finally:
            win32file.CloseHandle(pipe)


def _create_instance(name: str, attributes: object, first: bool) -> int:
    # أول نسخة تمنع أي عملية أخرى سبقت لحجز نفس الاسم
    flags = win32pipe.PIPE_ACCESS_DUPLEX | win32file.FILE_FLAG_OVERLAPPED
    if first:
        flags |= _FIRST_PIPE_INSTANCE
    mode = win32pipe.PIPE_TYPE_MESSAGE | win32pipe.PIPE_READMODE_MESSAGE | win32pipe.PIPE_WAIT
    return win32pipe.CreateNamedPipe(name, flags, mode, 1, MAX_MESSAGE, MAX_MESSAGE, 0, attributes)


def _wait_for_client(pipe: int, stop: threading.Event) -> bool:
    overlapped = pywintypes.OVERLAPPED()
    overlapped.hEvent = win32event.CreateEvent(None, True, False, None)
    try:
        code = win32pipe.ConnectNamedPipe(pipe, overlapped)
    except pywintypes.error:
        return False
    if code in (0, _PIPE_CONNECTED):
        return True  # العميل اتصل قبل أن نبدأ الانتظار
    result = win32event.WaitForSingleObject(overlapped.hEvent, _POLL_MS)
    if result == win32event.WAIT_OBJECT_0:
        return True
    win32file.CancelIo(pipe)
    return False


def _answer(pipe: int, handle: Callable[[bytes], bytes]) -> None:
    try:
        buffer = win32file.AllocateReadBuffer(MAX_MESSAGE + 1)
        size = _complete(pipe, lambda o: win32file.ReadFile(pipe, buffer, o))
        reply = handle(bytes(buffer[:size]))
        _complete(pipe, lambda o: win32file.WriteFile(pipe, reply, o))
        win32file.FlushFileBuffers(pipe)
    except pywintypes.error as exc:
        _log.warning("helper pipe exchange failed: %s", exc)
    finally:
        with contextlib.suppress(pywintypes.error):
            win32pipe.DisconnectNamedPipe(pipe)


def _complete(pipe: int, start: Callable[[object], object]) -> int:
    """عملية قراءة/كتابة متداخلة بمهلة؛ عميل عالق لا يستطيع تجميد المساعد."""
    overlapped = pywintypes.OVERLAPPED()
    overlapped.hEvent = win32event.CreateEvent(None, True, False, None)
    start(overlapped)
    if (
        win32event.WaitForSingleObject(overlapped.hEvent, _IO_TIMEOUT_MS)
        != win32event.WAIT_OBJECT_0
    ):
        win32file.CancelIo(pipe)
        raise pywintypes.error(0, "pipe", "client timed out")
    return int(win32file.GetOverlappedResult(pipe, overlapped, False))


_RETRYABLE = {2, 231}  # الأنبوب غير موجود لحظيًا أو مشغول بعميل آخر
_RETRY_S = 0.05


class PipeClient:
    """عميل الأداة: أي فشل اتصال يتحول إلى رد helper.unavailable بدل استثناء."""

    def __init__(self, name: str, timeout_ms: int = 2000) -> None:
        self._name = name
        self._timeout_ms = timeout_ms

    def call(self, request: HelperRequest) -> HelperResponse:
        try:
            return decode_response(self._exchange(encode_request(request)))
        except pywintypes.error as exc:
            return HelperResponse(False, "helper.unavailable", {"reason": exc.strerror})

    def _exchange(self, payload: bytes) -> bytes:
        handle = self._open()
        try:
            win32pipe.SetNamedPipeHandleState(handle, win32pipe.PIPE_READMODE_MESSAGE, None, None)
            win32file.WriteFile(handle, payload)
            _, data = win32file.ReadFile(handle, MAX_MESSAGE)
            return bytes(data)
        finally:
            win32file.CloseHandle(handle)

    def _open(self) -> int:
        # المساعد يعيد فتح نسخة الأنبوب بعد كل رد؛ نعيد المحاولة خلال المهلة بدل الفشل فورًا
        deadline = time.monotonic() + self._timeout_ms / 1000
        while True:
            try:
                return win32file.CreateFile(
                    self._name,
                    win32file.GENERIC_READ | win32file.GENERIC_WRITE,
                    0,
                    None,
                    win32file.OPEN_EXISTING,
                    0,
                    None,
                )
            except pywintypes.error as exc:
                if exc.winerror not in _RETRYABLE or time.monotonic() >= deadline:
                    raise
                time.sleep(_RETRY_S)
