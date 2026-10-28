"""مخزن ملفات إعدادات النماذج: ملف TOML لكل نسخة، ولا تُحذف نسخة قديمة أبدًا.

البنية: <root>/<id>/v<N>.toml — قابلة للقراءة والتعديل يدويًا.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import replace
from pathlib import Path
from typing import Any

import tomli_w

from llmperf.domain.profile import DEFAULT_LOAD_TIMEOUT_S, ModelProfile

_VALID_ID = re.compile(r"^[a-z0-9-]{1,48}$")
_VERSION_FILE = re.compile(r"^v(\d+)\.toml$")


class ProfileError(Exception):
    """خطأ برمز قابل للترجمة في الواجهة."""

    def __init__(self, code: str, **params: object) -> None:
        super().__init__(code)
        self.code = code
        self.params = params


class ProfileStore:
    def __init__(self, root: Path) -> None:
        self._root = root

    def list_latest(self) -> list[ModelProfile]:
        if not self._root.is_dir():
            return []
        ids = sorted(d.name for d in self._root.iterdir() if d.is_dir() and _VALID_ID.match(d.name))
        return [self.get(profile_id) for profile_id in ids if self.versions(profile_id)]

    def versions(self, profile_id: str) -> list[int]:
        folder = self._folder(profile_id)
        if not folder.is_dir():
            return []
        found = (_VERSION_FILE.match(f.name) for f in folder.iterdir())
        return sorted(int(m.group(1)) for m in found if m)

    def get(self, profile_id: str, version: int | None = None) -> ModelProfile:
        available = self.versions(profile_id)
        chosen = version if version is not None else (available[-1] if available else None)
        if chosen is None or chosen not in available:
            raise ProfileError("profile.not_found", id=profile_id, version=version)
        path = self._folder(profile_id) / f"v{chosen}.toml"
        return _from_document(profile_id, chosen, tomllib.loads(path.read_text(encoding="utf-8")))

    def save_new_version(self, profile: ModelProfile) -> ModelProfile:
        folder = self._folder(profile.id)
        if not profile.model.is_file():
            raise ProfileError("profile.model_missing", path=str(profile.model))
        # اسم مجرد (llama-server.exe) يُحل من PATH عند التشغيل؛ المسار الكامل يجب أن يوجد
        if profile.binary.parent != Path(".") and not profile.binary.is_file():
            raise ProfileError("profile.binary_missing", path=str(profile.binary))
        if profile.mmproj is not None and not profile.mmproj.is_file():
            raise ProfileError("profile.mmproj_missing", path=str(profile.mmproj))
        version = (self.versions(profile.id) or [0])[-1] + 1
        saved = replace(profile, version=version)
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"v{version}.toml"
        # "x" يمنع الكتابة فوق نسخة موجودة حتى لو حدث سباق بين عمليتين
        with target.open("x", encoding="utf-8") as handle:
            handle.write(tomli_w.dumps(_to_document(saved)))
        return saved

    def _folder(self, profile_id: str) -> Path:
        if not _VALID_ID.match(profile_id):
            raise ValueError(f"invalid profile id: {profile_id!r}")
        return self._root / profile_id


def _to_document(profile: ModelProfile) -> dict[str, Any]:
    document: dict[str, Any] = {
        "binary": str(profile.binary),
        "model": str(profile.model),
        "host": profile.host,
        "port": profile.port,
        "load_timeout_s": profile.load_timeout_s,
    }
    if profile.mmproj is not None:
        document["mmproj"] = str(profile.mmproj)
    document["flags"] = dict(profile.flags)
    return document


def _from_document(profile_id: str, version: int, document: dict[str, Any]) -> ModelProfile:
    mmproj = document.get("mmproj")
    return ModelProfile(
        id=profile_id,
        version=version,
        binary=Path(document["binary"]),
        model=Path(document["model"]),
        mmproj=Path(mmproj) if mmproj else None,
        host=document.get("host", "127.0.0.1"),
        port=int(document.get("port", 8080)),
        load_timeout_s=int(document.get("load_timeout_s", DEFAULT_LOAD_TIMEOUT_S)),
        flags=document.get("flags", {}),
    )
