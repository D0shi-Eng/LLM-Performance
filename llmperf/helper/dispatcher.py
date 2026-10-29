"""منفّذ طلبات المساعد: يفك الطلب ويتحقق منه ثم يوجّهه للمشغّل المناسب.

لا يرفع استثناءات للخارج أبدًا؛ كل فشل يصبح ردًا برمز قابل للترجمة حتى لا يسقط المساعد.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping

from llmperf.domain.helper_protocol import (
    HelperRequest,
    HelperResponse,
    decode_request,
    encode_response,
)
from llmperf.domain.ports import TweakDriver
from llmperf.domain.tweaks import TweakError

_log = logging.getLogger(__name__)


class Dispatcher:
    def __init__(
        self,
        drivers: Mapping[str, TweakDriver],
        restore_point: Callable[[], str],
        capture: Callable[[str, int], str] | None = None,
    ) -> None:
        self._drivers = drivers
        self._restore_point = restore_point
        self._capture = capture

    def handle(self, raw: bytes) -> bytes:
        return encode_response(self.execute(raw))

    def execute(self, raw: bytes) -> HelperResponse:
        try:
            request = decode_request(raw)
        except TweakError as exc:
            _log.warning("refused request: %s", exc.code)
            return HelperResponse(False, exc.code, dict(exc.params))
        _log.info("helper op=%s tweak=%s target=%s", request.op, request.tweak, request.target)
        if request.op == "ping":
            return HelperResponse(True)
        if request.op == "restore_point":
            return self._create_restore_point()
        if request.op == "capture_frames":
            return self._start_capture(request)
        return self._write(request)

    def _write(self, request: HelperRequest) -> HelperResponse:
        try:
            self._drivers[request.tweak].write(request.target, request.value)
        except TweakError as exc:
            return HelperResponse(False, exc.code, dict(exc.params))
        except OSError as exc:
            return HelperResponse(False, "tweak.write_failed", {"reason": str(exc)})
        return HelperResponse(True)

    def _start_capture(self, request: HelperRequest) -> HelperResponse:
        if self._capture is None:
            return HelperResponse(False, "capture.unavailable")
        try:
            name = self._capture(request.target, int(request.value or 0))
        except TweakError as exc:
            return HelperResponse(False, exc.code, dict(exc.params))
        return HelperResponse(True, params={"file": name})

    def _create_restore_point(self) -> HelperResponse:
        outcome = self._restore_point()
        if outcome == "failed":
            return HelperResponse(False, "restore_point.failed")
        return HelperResponse(True, params={"outcome": outcome})
