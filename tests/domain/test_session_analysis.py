from dataclasses import replace

import pytest

from llmperf.domain.frames import downsample, percentile_curve
from llmperf.domain.games import GpuProcess, game_candidates, session_action
from llmperf.domain.session_sensors import summarize
from llmperf.domain.telemetry import ThrottleReason
from tests.domain.test_telemetry import make_sample


def test_downsample_keeps_every_spike():
    frames = [7.0] * 10_000
    frames[4321] = 80.0
    reduced = downsample(frames, points=600)
    assert len(reduced) == 600
    assert max(reduced) == 80.0


def test_short_series_is_unchanged():
    assert downsample([1.0, 2.0], points=600) == [1.0, 2.0]


def test_percentile_curve_falls_at_the_tail():
    curve = dict(percentile_curve([10.0] * 980 + [50.0] * 20))
    assert curve[50.0] == pytest.approx(100)
    assert curve[99.0] == pytest.approx(20)
    assert percentile_curve([10.0] * 5) == []


def test_candidates_come_from_game_folders_or_real_gpu_use():
    processes = [
        GpuProcess("dwm.exe", r"C:\Windows\System32\dwm.exe", 30),
        GpuProcess("ChatGPT.exe", r"C:\Program Files\WindowsApps\ChatGPT.exe", 1),
        GpuProcess("ShellHost.exe", r"C:\Windows\SystemApps\ShellHost.exe", 40),
        GpuProcess("cs2.exe", r"D:\SteamLibrary\steamapps\common\CS2\cs2.exe", 0),
        GpuProcess("indie.exe", r"D:\Games\Indie\indie.exe", 55),
        GpuProcess("eldenring.exe", r"D:\steamapps\common\ER\eldenring.exe", 90),
        GpuProcess("CS2.exe", r"D:\SteamLibrary\steamapps\common\CS2\cs2.exe", 0),
    ]
    assert game_candidates(processes, ["eldenring.exe"]) == ["cs2.exe", "indie.exe"]


@pytest.mark.parametrize(
    ("game", "active", "action"),
    [
        ("cs2.exe", False, "start"),
        ("cs2.exe", True, None),
        (None, True, "end"),
        (None, False, None),
    ],
)
def test_session_action(game, active, action):
    assert session_action(game, active) == action


def test_sensor_summary_averages_and_flags_throttling():
    base = make_sample()
    hot = replace(
        base, gpu=replace(base.gpu, temp_c=78, throttle=frozenset({ThrottleReason.SW_THERMAL}))
    )
    cool = replace(base, gpu=replace(base.gpu, temp_c=60, throttle=frozenset()))
    summary = summarize([hot, cool, replace(base, gpu=None)])
    assert summary.samples == 2
    assert (summary.gpu_temp_max_c, summary.gpu_temp_avg_c) == (78, 69)
    assert summary.throttled is True
    assert summarize([replace(base, gpu=None)]) is None
