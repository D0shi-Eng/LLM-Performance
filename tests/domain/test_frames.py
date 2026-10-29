import pytest

from llmperf.domain.frames import change_pct, frame_stats


def test_too_few_frames_gives_no_verdict():
    assert frame_stats([16.7] * 29) is None


def test_steady_60_fps():
    stats = frame_stats([1000 / 60] * 600)
    assert stats.avg_fps == pytest.approx(60)
    assert stats.low_1_fps == pytest.approx(60)
    assert stats.stutters == 0
    assert stats.duration_s == pytest.approx(10)


def test_hitches_pull_lows_down_but_not_the_average_much():
    # 2% من الإطارات متقطعة: المتوسط يبقى قريبًا من 100 لكن أدنى 1% تنهار إلى 20
    times = [10.0] * 980 + [50.0] * 20
    stats = frame_stats(times)
    assert stats.avg_fps == pytest.approx(1000 * 1000 / (9800 + 1000))
    assert stats.avg_fps > 90
    assert stats.low_1_fps == pytest.approx(20)
    assert stats.low_01_fps == pytest.approx(20)
    assert stats.stutters == 20


def test_invalid_samples_are_ignored():
    stats = frame_stats([10.0] * 40 + [0.0, -1.0, float("nan"), float("inf")])
    assert stats.frames == 40


def test_change_pct():
    assert change_pct(100, 110) == pytest.approx(10)
    assert change_pct(0, 5) == 0.0
