"""حفظ إعدادات المستخدم (اللغة ونوع الأرقام) في ملف JSON بكتابة ذرية."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal, get_args

_log = logging.getLogger(__name__)

Lang = Literal["ar", "en"]
Digits = Literal["latn", "arab"]


@dataclass(frozen=True)
class Settings:
    lang: Lang = "ar"
    digits: Digits = "latn"

    @classmethod
    def from_mapping(cls, data: object) -> Settings:
        """يبني الإعدادات من قاموس خارجي؛ يرفع ValueError عند أي قيمة غير مدعومة."""
        if not isinstance(data, dict):
            raise ValueError("settings must be an object")
        lang = data.get("lang", cls.lang)
        digits = data.get("digits", cls.digits)
        if lang not in get_args(Lang) or digits not in get_args(Digits):
            raise ValueError("unsupported settings value")
        return cls(lang=lang, digits=digits)


class SettingsStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> Settings:
        try:
            return Settings.from_mapping(json.loads(self._path.read_text(encoding="utf-8")))
        except FileNotFoundError:
            return Settings()
        except (OSError, ValueError) as exc:
            # ملف تالف أو قيم غير صالحة: نعود للافتراضي بدل منع تشغيل الأداة
            _log.warning("Ignoring invalid settings file %s: %s", self._path, exc)
            return Settings()

    def save(self, settings: Settings) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._path.with_suffix(".tmp")
        temporary.write_text(json.dumps(asdict(settings)), encoding="utf-8")
        os.replace(temporary, self._path)
