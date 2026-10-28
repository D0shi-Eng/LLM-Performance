"""المسارات الوحيدة التي يكتب فيها التطبيق أو يقرأ منها ملفاته."""

from __future__ import annotations

import os
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parents[2]


def app_data_dir() -> Path:
    """%LOCALAPPDATA%\\LLMPerf — كل ما يكتبه التطبيق يبقى هنا."""
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "LLMPerf"


def ui_dist_dir() -> Path:
    return _PROJECT_ROOT / "ui" / "dist"
