"""حفظ إعدادات المستخدم (اللغة، الأرقام، عتبات الحرارة) في ملف JSON بكتابة ذرية."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Literal, get_args

_log = logging.getLogger(__name__)

Lang = Literal["ar", "en"]
Digits = Literal["latn", "arab"]
Theme = Literal["system", "light", "dark"]

# الحد الأعلى المسموح لعتبة الإيقاف؛ لا يُسمح بتشغيل الكرت فوقه مهما كان الإعداد
MAX_STOP_TEMP_C = 85
MIN_STOP_TEMP_C = 60


@dataclass(frozen=True)
class Settings:
    lang: Lang = "ar"
    digits: Digits = "latn"
    warn_temp_c: int = 75
    stop_temp_c: int = 80
    allow_without_sensor: bool = False
    theme: Theme = "system"

    @classmethod
    def from_mapping(cls, data: object) -> Settings:
        """يبني الإعدادات من قاموس خارجي؛ يرفع ValueError عند أي قيمة غير مدعومة."""
        if not isinstance(data, dict):
            raise ValueError("settings must be an object")
        known = {f.name for f in fields(cls)}
        settings = cls(**{k: v for k, v in data.items() if k in known})
        settings.validate()
        return settings

    def validate(self) -> None:
        if self.lang not in get_args(Lang) or self.digits not in get_args(Digits):
            raise ValueError("unsupported language or digits")
        if self.theme not in get_args(Theme):
            raise ValueError("unsupported theme")
        if not all(isinstance(v, int) for v in (self.warn_temp_c, self.stop_temp_c)):
            raise ValueError("temperatures must be integers")
        if not MIN_STOP_TEMP_C <= self.stop_temp_c <= MAX_STOP_TEMP_C:
            raise ValueError("stop temperature out of range")
        if self.warn_temp_c >= self.stop_temp_c:
            raise ValueError("warning temperature must be below stop temperature")
        if not isinstance(self.allow_without_sensor, bool):
            raise ValueError("allow_without_sensor must be boolean")


class SettingsStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> Settings:
        try:
            return Settings.from_mapping(json.loads(self._path.read_text(encoding="utf-8")))
        except FileNotFoundError:
            return Settings()
        except (OSError, ValueError, TypeError) as exc:
            # ملف تالف أو قيم غير صالحة: نعود للافتراضي بدل منع تشغيل الأداة
            _log.warning("Ignoring invalid settings file %s: %s", self._path, exc)
            return Settings()

    def save(self, settings: Settings) -> None:
        settings.validate()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._path.with_suffix(".tmp")
        temporary.write_text(json.dumps(asdict(settings)), encoding="utf-8")
        os.replace(temporary, self._path)
