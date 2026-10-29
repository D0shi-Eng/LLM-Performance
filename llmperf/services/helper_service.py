"""حالة المساعد بصلاحيات المدير: مثبّت؟ يعمل؟ وتشغيله وإبقاؤه حيًا أثناء عمل الأداة.

التثبيت وإلغاؤه يطلبان نافذة UAC يقرّها المستخدم بنفسه؛ الخدمة لا تتجاوز ذلك أبدًا.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass

from llmperf.domain.helper_protocol import HelperRequest
from llmperf.domain.ports import HelperChannel

_log = logging.getLogger(__name__)

HEARTBEAT_S = 60.0
START_WAIT_S = 10.0
_START_POLL_S = 0.5


@dataclass(frozen=True)
class HelperStatus:
    installed: bool
    running: bool


@dataclass(frozen=True)
class HelperDeps:
    channel: HelperChannel
    task_exists: Callable[[], bool]
    run_task: Callable[[], bool]
    request_install: Callable[[], bool]
    request_uninstall: Callable[[], bool]
    # يُستدعى عند كل انتقال من "متوقف" إلى "يعمل" (لإعادة تطبيق حد الطاقة)
    on_ready: Callable[[], object]


class HelperService:
    def __init__(self, deps: HelperDeps, sleep: Callable[[float], object] = asyncio.sleep) -> None:
        self._deps = deps
        self._sleep = sleep
        self._was_running = False

    def status(self) -> HelperStatus:
        installed = self._deps.task_exists()
        running = installed and self._deps.channel.call(HelperRequest("ping")).ok
        return HelperStatus(installed, running)

    def request_install(self) -> bool:
        """يفتح نافذة UAC؛ True تعني أن المستخدم وافق وبدأ التثبيت."""
        return self._deps.request_install()

    def request_uninstall(self) -> bool:
        return self._deps.request_uninstall()

    async def ensure_running(self) -> bool:
        """يشغّل المهمة إن كانت مثبتة ولا تعمل، وينتظر جاهزيتها قليلًا."""
        status = await asyncio.to_thread(self.status)
        if status.running or not status.installed:
            return await self._mark(status.running)
        await asyncio.to_thread(self._deps.run_task)
        waited = 0.0
        while waited < START_WAIT_S:
            await self._sleep(_START_POLL_S)
            waited += _START_POLL_S
            if (await asyncio.to_thread(self.status)).running:
                return await self._mark(True)
        _log.warning("Helper task started but did not answer within %.0fs", START_WAIT_S)
        return await self._mark(False)

    async def keep_alive(self) -> None:
        """نبضة دورية تمنع المساعد من الإغلاق الذاتي وتعيد تشغيله إن سقط."""
        while True:
            try:
                await self.ensure_running()
            except Exception:
                # النبضة لا تسقط أبدًا: فشل واحد لا يوقف المراقبة
                _log.exception("Helper heartbeat failed")
            await self._sleep(HEARTBEAT_S)

    async def _mark(self, running: bool) -> bool:
        became_ready = running and not self._was_running
        self._was_running = running
        if became_ready:
            _log.info("Helper is ready")
            # إعادة التطبيق تمر عبر الأنبوب (عملية حاجبة) فتُنفَّذ خارج حلقة الأحداث
            await asyncio.to_thread(self._deps.on_ready)
        return running
