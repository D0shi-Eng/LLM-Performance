"""كتالوج نصوص الخلفية (الإشعارات فقط)؛ كل نصوص الواجهة في ملفات الواجهة."""

from __future__ import annotations

import tomllib
from pathlib import Path

_DIR = Path(__file__).parent
LANGS = ("ar", "en")


class Catalog:
    def __init__(self) -> None:
        self._texts = {lang: _flatten(_load(lang)) for lang in LANGS}

    def translate(self, lang: str, key: str, **params: object) -> str:
        """مفتاح مجهول يُرجع نفسه بدل الانهيار؛ معامل ناقص يُبقي النص كما هو."""
        template = self._texts.get(lang, self._texts["en"]).get(key, key)
        try:
            return template.format(**params)
        except (KeyError, IndexError):
            return template


def _load(lang: str) -> dict[str, object]:
    return tomllib.loads((_DIR / f"{lang}.toml").read_text(encoding="utf-8"))


def _flatten(node: dict[str, object], prefix: str = "") -> dict[str, str]:
    flat: dict[str, str] = {}
    for key, value in node.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            flat.update(_flatten(value, path))
        else:
            flat[path] = str(value)
    return flat
