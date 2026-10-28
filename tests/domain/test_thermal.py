from llmperf.domain.thermal import ThermalEvent, ThermalPolicy


def feed(policy, temps):
    return [policy.observe(t) for t in temps]


def test_four_hot_samples_then_cool_do_not_stop():
    events = feed(ThermalPolicy(75, 80), [81, 82, 83, 84, 70])
    assert ThermalEvent.STOP not in events


def test_five_consecutive_hot_samples_stop_once():
    events = feed(ThermalPolicy(75, 80), [80] * 7)
    assert events.count(ThermalEvent.STOP) == 1
    assert events[4] == ThermalEvent.STOP


def test_warning_fires_once_at_edge():
    events = feed(ThermalPolicy(75, 80), [76] * 8)
    assert events.count(ThermalEvent.WARN) == 1
    assert events[4] == ThermalEvent.WARN


def test_recovered_after_five_cool_samples():
    policy = ThermalPolicy(75, 80)
    feed(policy, [76] * 5)
    events = feed(policy, [60] * 5)
    assert events[-1] == ThermalEvent.RECOVERED


def test_sensor_lost_reported_once_after_valid_readings():
    policy = ThermalPolicy(75, 80)
    events = feed(policy, [60, None, None])
    assert events == [ThermalEvent.NONE, ThermalEvent.SENSOR_LOST, ThermalEvent.NONE]


def test_no_reading_ever_is_not_sensor_loss():
    assert feed(ThermalPolicy(75, 80), [None, None]) == [ThermalEvent.NONE] * 2


def test_gap_in_readings_resets_consecutive_count():
    events = feed(ThermalPolicy(75, 80), [81, 81, 81, None, 81, 81])
    assert ThermalEvent.STOP not in events


def test_stop_repeats_while_heat_persists():
    # مراجعة I4: بعد STOP أول، استمرار الحرارة يجب أن يعيد STOP (خادم شُغّل من جديد مثلًا)
    events = feed(ThermalPolicy(75, 80), [82] * 10)
    assert events.count(ThermalEvent.STOP) == 2
    assert events[4] == ThermalEvent.STOP and events[9] == ThermalEvent.STOP


def test_normal_flag_tracks_level():
    policy = ThermalPolicy(75, 80)
    assert policy.normal is True
    feed(policy, [76] * 5)
    assert policy.normal is False
    feed(policy, [60] * 5)
    assert policy.normal is True
