"""خدمة المستشار: تجمع حالة الجهاز الحالية وتطبّق القواعد، وتنفّذ الإصلاحات الآمنة بنقرة.

حقائق الجهاز البطيئة (خطة الطاقة، سرعة الرام) تُقرأ مرة كل دقيقة على الأكثر.
الإجراء الوحيد المسموح الآن: تبديل خطة الطاقة إلى "أداء عالٍ" — لا يحتاج صلاحيات
مدير ويمكن التراجع عنه من إعدادات ويندوز.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass

from llmperf.domain.advisor import (
    HIGH_PERFORMANCE_PLAN,
    Advice,
    AdvisorInputs,
    advise,
    rated_ram_mhz,
)
from llmperf.domain.discovery import DiscoveredServer
from llmperf.domain.telemetry import TelemetrySample

_log = logging.getLogger(__name__)

FACTS_TTL_S = 60.0
_ACTIONS = {"power_plan_high": HIGH_PERFORMANCE_PLAN}


@dataclass(frozen=True)
class MachineFacts:
    power_plan: str
    ram_configured_mhz: int | None
    ram_part: str


_UNKNOWN_FACTS = MachineFacts(power_plan="", ram_configured_mhz=None, ram_part="")


class AdvisorService:
    def __init__(
        self,
        latest: Callable[[], TelemetrySample | None],
        discovered: Callable[[], list[DiscoveredServer]],
        watched: Callable[[], str],
        read_facts: Callable[[], MachineFacts],
        set_power_plan: Callable[[str], bool],
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        self._latest = latest
        self._discovered = discovered
        self._watched = watched
        self._read_facts = read_facts
        self._set_power_plan = set_power_plan
        self._now = now
        self._facts: MachineFacts | None = None
        self._facts_at = 0.0

    def advice(self) -> list[Advice]:
        facts = self._facts_cached()
        return advise(
            AdvisorInputs(
                sample=self._latest(),
                power_plan=facts.power_plan,
                ram_configured_mhz=facts.ram_configured_mhz,
                ram_rated_mhz=rated_ram_mhz(facts.ram_part),
                competing_servers=self._competing(),
            )
        )

    def apply(self, action: str) -> bool:
        if action not in _ACTIONS:
            raise ValueError(f"unknown action: {action}")
        applied = self._set_power_plan(_ACTIONS[action])
        _log.info("Advisor action %s applied=%s", action, applied)
        # نعيد قراءة الحقائق فورًا حتى تختفي التوصية التي عولجت
        self._facts = None
        return applied

    def _facts_cached(self) -> MachineFacts:
        if self._facts is None or self._now() - self._facts_at >= FACTS_TTL_S:
            try:
                self._facts = self._read_facts()
                self._facts_at = self._now()
            except Exception as exc:
                # استعلام نظام بطيء أو فاشل (WMI عند الإقلاع) لا يُسقط المستشار:
                # نبقي آخر حقائق معروفة، أو "غير معروف"، ونعيد المحاولة في الطلب التالي
                _log.warning("Machine facts unavailable: %s", exc)
        return self._facts or _UNKNOWN_FACTS

    def _competing(self) -> list[str]:
        """خوادم نماذج أخرى تحجز ذاكرة الكرت غير الخادم المراقَب."""
        watched = self._watched()
        names: list[str] = []
        for server in self._discovered():
            if server.url == watched:
                continue
            loaded = server.loaded if server.kind == "ollama" else server.models
            if loaded:
                names.append(f"{server.kind} :{server.port} ({', '.join(loaded[:2])})")
        return names
