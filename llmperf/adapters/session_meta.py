"""ملف بيانات جانبي لكل جلسة التقاط (ملخص الحساسات) بجوار ملف CSV نفسه."""

from __future__ import annotations

import json
import re
from pathlib import Path

_NAME = re.compile(r"^[\w.-]{1,120}\.csv\Z")


class SessionMetaStore:
    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def load(self, name: str) -> dict[str, object] | None:
        path = self._path(name)
        if path is None or not path.exists():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        return data if isinstance(data, dict) else None

    def save(self, name: str, data: dict[str, object]) -> None:
        path = self._path(name)
        if path is None:
            return
        self._folder.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")

    def _path(self, name: str) -> Path | None:
        # الاسم يأتي من قائمة الملفات لا من المستخدم، ومع ذلك لا نقبل إلا اسم ملف بسيط
        return self._folder / f"{name}.meta.json" if _NAME.match(name) else None
