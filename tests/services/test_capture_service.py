import pytest

from llmperf.dev.fake_helper import InProcessHelper
from llmperf.domain.session_sensors import SensorSummary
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


class MetaWorld(World):
    def __init__(self):
        super().__init__()
        self.meta = {}
        self.windows = []
        self.service = CaptureService(
            self.helper,
            list_files=lambda: list(self.files),
            read_frames=lambda name: self.files[name],
            capturing=lambda: self.capturing,
            now=lambda: self.clock[0],
            sensor_window=self.window,
            load_meta=self.meta.get,
            save_meta=self.meta.__setitem__,
            wall=lambda: 1000.0,
        )

    def window(self, start, end):
        self.windows.append((start, end))
        return SensorSummary(10, 70.0, 74, 2700.0, 160.0, 97.0, False)


def test_sensors_from_the_capture_window_are_saved_once():
    world = MetaWorld()
    world.service.start("cs2.exe", 20)
    world.files[NAME] = [7.0] * 300
    world.clock[0] = 30.0
    first = world.service.sessions()[0]
    world.service.sessions()
    assert world.windows == [(1000.0, 1020.0)]
    assert first.sensors.gpu_temp_max_c == 74
    assert NAME in world.meta


def test_detail_returns_series_and_curve():
    world = MetaWorld()
    world.files[NAME] = [7.0] * 2000 + [40.0]
    detail = world.service.detail(NAME)
    assert len(detail.series_ms) == 600 and max(detail.series_ms) == 40.0
    assert dict(detail.curve)[50.0] == pytest.approx(1000 / 7)


@pytest.mark.parametrize("name", ["../x.csv", "20261029-210000_cs2.exe.csv"])
def test_detail_only_for_existing_well_formed_files(name):
    world = MetaWorld()
    assert code_of(lambda: world.service.detail(name)) == "capture.not_found"


def test_old_meta_with_unknown_fields_is_ignored():
    world = MetaWorld()
    world.files[NAME] = [7.0] * 100
    world.meta[NAME] = {"sensors": {"unexpected": 1}}
    assert world.service.sessions()[0].sensors is None
