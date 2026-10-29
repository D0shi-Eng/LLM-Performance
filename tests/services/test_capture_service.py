import pytest

from llmperf.dev.fake_helper import InProcessHelper
from llmperf.domain.tweaks import TweakError
from llmperf.services.capture_service import CaptureService

NAME = "20261029-210000_cs2.exe.csv"


class World:
    def __init__(self):
        self.clock = [0.0]
        self.files: dict[str, list[float]] = {}
        self.capturing = False
        self.helper = InProcessHelper({}, capture=lambda proc, sec: NAME)
        self.service = CaptureService(
            self.helper,
            list_files=lambda: list(self.files),
            read_frames=lambda name: self.files[name],
            capturing=lambda: self.capturing,
            now=lambda: self.clock[0],
        )


def code_of(fn):
    with pytest.raises(TweakError) as info:
        fn()
    return info.value.code


def test_capture_goes_through_helper_and_shows_recording():
    world = World()
    assert world.service.start("cs2.exe", 20) == NAME
    assert [s.state for s in world.service.sessions()] == ["recording"]


def test_finished_capture_shows_stats_once_file_is_complete():
    world = World()
    world.service.start("cs2.exe", 20)
    world.files[NAME] = [10.0] * 200
    world.clock[0] = 26.0
    session = world.service.sessions()[0]
    assert (session.state, session.process, round(session.stats.avg_fps)) == (
        "ready",
        "cs2.exe",
        100,
    )


def test_still_capturing_after_deadline_stays_recording():
    world = World()
    world.service.start("cs2.exe", 20)
    world.capturing = True
    world.clock[0] = 60.0
    assert world.service.sessions()[0].state == "recording"


def test_too_few_frames_is_reported_as_empty():
    world = World()
    world.files[NAME] = [10.0] * 3
    assert world.service.sessions()[0].state == "empty"


def test_one_capture_at_a_time():
    world = World()
    world.service.start("cs2.exe", 20)
    assert code_of(lambda: world.service.start("cs2.exe", 20)) == "capture.busy"


@pytest.mark.parametrize(
    ("process", "seconds", "code"),
    [("cs2", 20, "tweak.invalid_target"), ("cs2.exe", 2, "capture.invalid_duration")],
)
def test_invalid_requests_never_reach_helper(process, seconds, code):
    world = World()
    assert code_of(lambda: world.service.start(process, seconds)) == code
    assert world.helper.requests == []


def test_helper_unavailable_is_reported():
    world = World()
    world.helper.available = False
    assert code_of(lambda: world.service.start("cs2.exe", 20)) == "helper.unavailable"


def test_foreign_files_are_ignored():
    world = World()
    world.files["notes.txt"] = []
    world.files["../evil.csv"] = []
    assert world.service.sessions() == []
