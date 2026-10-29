"""مساعد داخل العملية للاختبارات والوضع الوهمي.

نفس المنفّذ ونفس الترميز، لكن بلا أنبوب ولا رفع صلاحيات.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

from llmperf.domain.helper_protocol import (
    HelperRequest,
    HelperResponse,
    decode_response,
    encode_request,
)
from llmperf.domain.ports import TweakDriver
from llmperf.helper.dispatcher import Dispatcher


class InProcessHelper:
    def __init__(
        self,
        drivers: Mapping[str, TweakDriver],
        restore_point: Callable[[], str] = lambda: "created",
        available: bool = True,
        capture: Callable[[str, int], str] | None = None,
    ) -> None:
        self._dispatcher = Dispatcher(drivers, restore_point, capture)
        self.available = available
        self.requests: list[HelperRequest] = []

    def call(self, request: HelperRequest) -> HelperResponse:
        if not self.available:
            return HelperResponse(False, "helper.unavailable")
        self.requests.append(request)
        return decode_response(self._dispatcher.handle(encode_request(request)))


class FakeHelperControl:
    """تثبيت وتشغيل وهميان للمساعد في الوضع الوهمي: الموافقة على UAC تُحاكى فورًا."""

    def __init__(self, helper: InProcessHelper) -> None:
        self._helper = helper
        self.installed = False
        helper.available = False

    def task_exists(self) -> bool:
        return self.installed

    def run_task(self) -> bool:
        self._helper.available = self.installed
        return self.installed

    def request_install(self) -> bool:
        self.installed = True
        return True

    def request_uninstall(self) -> bool:
        self.installed = False
        self._helper.available = False
        return True
