from llmperf.domain.rate import GenerationRateTracker
from llmperf.domain.telemetry import SlotInfo


def slot(n_decoded: int, *, id_task: int = 5, processing: bool = True) -> SlotInfo:
    return SlotInfo(
        id=0, id_task=id_task, n_ctx=16384, is_processing=processing, n_decoded=n_decoded
    )


def test_first_update_returns_none():
    assert GenerationRateTracker().update(0.0, [slot(100)], None) is None


def test_rate_from_n_decoded_delta():
    tracker = GenerationRateTracker()
    tracker.update(0.0, [slot(100)], None)
    assert tracker.update(2.0, [slot(180)], None) == 40.0


def test_new_task_resets_without_negative_rate():
    tracker = GenerationRateTracker()
    tracker.update(0.0, [slot(500, id_task=5)], None)
    assert tracker.update(1.0, [slot(10, id_task=6)], None) == 0.0


def test_idle_slots_give_zero():
    tracker = GenerationRateTracker()
    tracker.update(0.0, [slot(0, processing=False)], None)
    assert tracker.update(1.0, [slot(0, processing=False)], None) == 0.0


def test_counter_fallback_when_slots_missing():
    tracker = GenerationRateTracker()
    tracker.update(0.0, None, 1000.0)
    assert tracker.update(1.0, None, 1035.0) == 35.0


def test_counter_reset_never_negative():
    tracker = GenerationRateTracker()
    tracker.update(0.0, None, 1000.0)
    assert tracker.update(1.0, None, 3.0) == 0.0


def test_non_increasing_time_returns_none():
    tracker = GenerationRateTracker()
    tracker.update(5.0, [slot(100)], None)
    assert tracker.update(5.0, [slot(120)], None) is None


def test_last_request_rate_is_average_of_active_samples():
    tracker = GenerationRateTracker()
    tracker.update(0.0, [slot(0)], None)
    tracker.update(1.0, [slot(40)], None)
    tracker.update(2.0, [slot(82)], None)
    tracker.update(3.0, [slot(82, processing=False)], None)
    assert tracker.last_request_rate() == 41.0


def test_new_request_replaces_last_request_rate():
    tracker = GenerationRateTracker()
    tracker.update(0.0, [slot(0, id_task=1)], None)
    tracker.update(1.0, [slot(40, id_task=1)], None)
    tracker.update(2.0, [slot(0, id_task=1, processing=False)], None)
    tracker.update(3.0, [slot(0, id_task=2)], None)
    tracker.update(4.0, [slot(30, id_task=2)], None)
    assert tracker.last_request_rate() == 30.0


def test_no_request_yet_has_no_last_rate():
    assert GenerationRateTracker().last_request_rate() is None


def test_prompt_processing_zero_samples_do_not_dilute_generation_average():
    tracker = GenerationRateTracker()
    tracker.update(0.0, [slot(0)], None)
    tracker.update(1.0, [slot(0)], None)  # معالجة الطلب: لا توكنات مولّدة بعد
    tracker.update(2.0, [slot(45)], None)
    tracker.update(3.0, [slot(45, processing=False)], None)
    assert tracker.last_request_rate() == 45.0
