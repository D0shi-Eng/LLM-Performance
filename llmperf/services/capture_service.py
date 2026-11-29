"""جلسات التقاط الإطارات: بدء التقاط عبر المساعد، وعرض نتائج الجلسات السابقة بإحصاءاتها.

الملفات يكتبها PresentMon في مجلد ثابت يحدده المساعد؛ الخدمة لا تقبل إلا أسماء بنمط معروف.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Literal

from llmperf.domain.frames import FrameStats, downsample, frame_stats, percentile_curve
from llmperf.domain.games import CAPTURE_MAX_S, CAPTURE_MIN_S, is_exe_name
from llmperf.domain.helper_protocol import HelperRequest
from llmperf.domain.ports import HelperChannel
from llmperf.domain.session_sensors import SensorSummary
from llmperf.domain.tweaks import TweakError

FILE_NAME = re.compile(r"^(\d{8}-\d{6})_([\w.-]{1,64}\.exe)\.csv\Z", re.IGNORECASE)
MAX_SESSIONS = 50
# مهلة بعد انتهاء المدة حتى ينهي PresentMon كتابة الملف
_FINISH_GRACE_S = 5.0

State = Literal["recording", "ready", "empty"]


@dataclass(frozen=True)
class CaptureSession:
    file: str
    process: str
    started: str
    state: State
    stats: FrameStats | None
    sensors: SensorSummary | None = None


@dataclass(frozen=True)
class SessionDetail:
    session: CaptureSession
    series_ms: list[float]
    curve: list[tuple[float, float]]


SensorWindow = Callable[[float, float], SensorSummary | None]


class CaptureService:
    def __init__(
        self,
        helper: HelperChannel,
        list_files: Callable[[], list[str]],
        read_frames: Callable[[str], list[float]],
        capturing: Callable[[], bool],
        tool_present: Callable[[], bool] = lambda: True,
        now: Callable[[], float] = time.monotonic,
        sensor_window: SensorWindow = lambda start, end: None,
        load_meta: Callable[[str], dict[str, object] | None] = lambda name: None,
        save_meta: Callable[[str, dict[str, object]], None] = lambda name, data: None,
        wall: Callable[[], float] = time.time,
    ) -> None:
        self.tool_present = tool_present
        self._sensor_window = sensor_window
        self._load_meta = load_meta
        self._save_meta = save_meta
        self._wall = wall
        # نافذة كل التقاط بالوقت الحقيقي لربطها بعينات الحساسات بعد انتهائه
        self._windows: dict[str, tuple[float, float]] = {}
        self._helper = helper
        self._list_files = list_files
        self._read_frames = read_frames
        self._capturing = capturing
        self._now = now
        self._pending: dict[str, float] = {}
        self._stats: dict[str, FrameStats | None] = {}

    def start(self, process: str, seconds: int) -> str:
        if not is_exe_name(process):
            raise TweakError("tweak.invalid_target")
        if not isinstance(seconds, int) or not CAPTURE_MIN_S <= seconds <= CAPTURE_MAX_S:
            raise TweakError("capture.invalid_duration", min=CAPTURE_MIN_S, max=CAPTURE_MAX_S)
        if any(self._recording(name) for name in self._pending):
            raise TweakError("capture.busy")
        response = self._helper.call(HelperRequest("capture_frames", target=process, value=seconds))
        if not response.ok:
            raise TweakError(response.code or "helper.unavailable", **response.params)
        name = str(response.params.get("file", ""))
        if not FILE_NAME.match(name):
            raise TweakError("helper.bad_response")
        self._pending[name] = self._now() + seconds + _FINISH_GRACE_S
        started = self._wall()
        self._windows[name] = (started, started + seconds)
        return name

    def sessions(self) -> list[CaptureSession]:
        names = {n for n in self._list_files() if FILE_NAME.match(n)} | set(self._pending)
        newest = sorted(names, reverse=True)[:MAX_SESSIONS]
        return [self._session(name) for name in newest]

    def detail(self, name: str) -> SessionDetail:
        """سلسلة زمن الإطار المختصرة ومنحنى المئين لجلسة مكتملة، للرسم."""
        if not FILE_NAME.match(name) or name not in self._list_files():
            raise TweakError("capture.not_found")
        session = self._session(name)
        frames = [] if session.state == "recording" else self._read_frames(name)
        return SessionDetail(session, downsample(frames), percentile_curve(frames))

    def _session(self, name: str) -> CaptureSession:
        match = FILE_NAME.match(name)
        assert match is not None
        started, process = match.groups()
        if self._recording(name):
            return CaptureSession(name, process, started, "recording", None)
        if name not in self._stats:
            # الملف المكتمل لا يتغير؛ نحسب إحصاءاته مرة واحدة
            self._stats[name] = frame_stats(self._read_frames(name))
            self._pending.pop(name, None)
            self._store_sensors(name)
        stats = self._stats[name]
        state: State = "ready" if stats else "empty"
        return CaptureSession(name, process, started, state, stats, self._sensors(name))

    def _store_sensors(self, name: str) -> None:
        window = self._windows.pop(name, None)
        summary = self._sensor_window(*window) if window else None
        if summary is not None:
            self._save_meta(name, {"sensors": asdict(summary)})

    def _sensors(self, name: str) -> SensorSummary | None:
        data = self._load_meta(name)
        sensors = data.get("sensors") if isinstance(data, dict) else None
        try:
            return SensorSummary(**sensors) if isinstance(sensors, dict) else None
        except TypeError:
            # ملف بيانات من إصدار أقدم بحقول مختلفة: نتجاهله بدل كسر القائمة
            return None

    def _recording(self, name: str) -> bool:
        deadline = self._pending.get(name)
        return deadline is not None and (self._now() < deadline or self._capturing())
