"""حساب سرعة التوليد الحية (توكن/ثانية) من عدّادات llama-server المتزايدة."""

from __future__ import annotations

from collections.abc import Sequence

from llmperf.domain.telemetry import SlotInfo

# مفتاح التتبع لكل slot: (رقم المهمة، عدد التوكنات المولّدة)
_SlotState = dict[int, tuple[int, int]]


class GenerationRateTracker:
    """يحسب الفرق بين قراءتين متتاليتين.

    المصدر المفضل هو /slots لأنه يتحدث أثناء التوليد؛ وعند غيابه نرجع لعدّاد
    tokens_predicted_total من /metrics. أي نقصان (مهمة جديدة أو إعادة تشغيل)
    يُعامل صفرًا ولا ينتج سرعة سالبة أبدًا.
    """

    def __init__(self) -> None:
        self._t: float | None = None
        self._slots: _SlotState = {}
        self._counter: float | None = None
        # متوسط سرعة الطلب الجاري/الأخير: يبقى ظاهرًا حين يصبح الخادم خاملًا
        self._request_rates: list[float] = []
        self._last_request: float | None = None
        self._active = False

    def last_request_rate(self) -> float | None:
        if self._active and self._request_rates:
            return round(sum(self._request_rates) / len(self._request_rates), 2)
        return self._last_request

    def update(
        self,
        t: float,
        slots: Sequence[SlotInfo] | None,
        tokens_predicted_total: float | None,
    ) -> float | None:
        previous_t, previous_slots, previous_counter = self._t, self._slots, self._counter
        self._t = t
        self._slots = _processing_state(slots)
        self._counter = tokens_predicted_total

        if previous_t is None:
            return None
        elapsed = t - previous_t
        if elapsed <= 0:
            return None
        if slots is not None:
            rate = _slots_delta(previous_slots, self._slots) / elapsed
            self._track_request(previous_slots, rate)
            return rate
        if tokens_predicted_total is not None and previous_counter is not None:
            return max(0.0, tokens_predicted_total - previous_counter) / elapsed
        return None

    def _track_request(self, previous: _SlotState, rate: float) -> None:
        processing = bool(self._slots)
        new_task = processing and any(
            previous.get(slot_id, (None,))[0] != task for slot_id, (task, _) in self._slots.items()
        )
        if new_task and self._request_rates:
            # بدأ طلب جديد: الطلب السابق صار "الأخير"
            self._last_request = round(sum(self._request_rates) / len(self._request_rates), 2)
            self._request_rates = []
        if processing and not new_task and rate > 0:
            self._request_rates.append(rate)
        if not processing and self._request_rates:
            self._last_request = round(sum(self._request_rates) / len(self._request_rates), 2)
            self._request_rates = []
        self._active = processing


def _processing_state(slots: Sequence[SlotInfo] | None) -> _SlotState:
    if not slots:
        return {}
    return {s.id: (s.id_task, s.n_decoded) for s in slots if s.is_processing}


def _slots_delta(before: _SlotState, after: _SlotState) -> int:
    delta = 0
    for slot_id, (task, decoded) in after.items():
        previous = before.get(slot_id)
        # نحسب فقط الـslot التي استمرت على نفس المهمة بين القراءتين
        if previous is not None and previous[0] == task:
            delta += max(0, decoded - previous[1])
    return delta
