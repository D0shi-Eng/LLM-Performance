"""سياسة الحماية الحرارية: أحداث على الحواف فقط (عند التغير)، لا عند كل عيّنة.

شرط العيّنات المتتالية يمنع ردة فعل على قفزة لحظية في الحرارة، وأي فجوة في
القراءات تعيد العد من الصفر لأننا لا نملك دليلًا على استمرار الحرارة خلالها.
"""

from __future__ import annotations

from enum import StrEnum

DEFAULT_CONSECUTIVE = 5


class ThermalEvent(StrEnum):
    NONE = "none"
    WARN = "warn"
    STOP = "stop"
    SENSOR_LOST = "sensor_lost"
    RECOVERED = "recovered"


class _Level(StrEnum):
    NORMAL = "normal"
    WARN = "warn"
    STOP = "stop"


class ThermalPolicy:
    def __init__(self, warn_c: int, stop_c: int, consecutive: int = DEFAULT_CONSECUTIVE) -> None:
        self.warn_c = warn_c
        self.stop_c = stop_c
        self._needed = consecutive
        self._level = _Level.NORMAL
        self._hot = 0
        self._warm = 0
        self._cool = 0
        self._seen_reading = False
        self._sensor_lost = False

    @property
    def normal(self) -> bool:
        return self._level is _Level.NORMAL

    def observe(self, temp_c: int | None) -> ThermalEvent:
        if temp_c is None:
            return self._on_missing()
        self._seen_reading = True
        self._sensor_lost = False
        self._hot = self._hot + 1 if temp_c >= self.stop_c else 0
        self._warm = self._warm + 1 if temp_c >= self.warn_c else 0
        self._cool = self._cool + 1 if temp_c < self.warn_c else 0

        if self._hot >= self._needed:
            # يتكرر STOP كل N عيّنات ما دامت الحرارة فوق العتبة (خادم أعيد تشغيله مثلًا)
            self._level = _Level.STOP
            self._hot = 0
            return ThermalEvent.STOP
        if self._level is _Level.NORMAL and self._warm >= self._needed:
            self._level = _Level.WARN
            return ThermalEvent.WARN
        if self._level is not _Level.NORMAL and self._cool >= self._needed:
            self._level = _Level.NORMAL
            return ThermalEvent.RECOVERED
        return ThermalEvent.NONE

    def _on_missing(self) -> ThermalEvent:
        self._hot = self._warm = self._cool = 0
        if self._seen_reading and not self._sensor_lost:
            self._sensor_lost = True
            return ThermalEvent.SENSOR_LOST
        return ThermalEvent.NONE
