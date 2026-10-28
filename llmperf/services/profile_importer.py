"""استيراد خوادم llama الجارية كملفات إعدادات، مع تفعيل --metrics.

الاستيراد يقرأ أمر العملية فقط ولا يلمسها؛ ونفس الأمر لا يُنشئ نسخة مكررة.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import replace

from llmperf.adapters.profile_store import ProfileError, ProfileStore
from llmperf.domain.profile import build_argv, parse_command, with_flag

_SLUG_INVALID = re.compile(r"[^a-z0-9]+")
_MAX_ID = 48


class RunningCommand:
    """ما يحتاجه المستورد من العملية الجارية."""

    argv: list[str]


class ProfileImporter:
    def __init__(
        self,
        store: ProfileStore,
        find_running: Callable[[set[int]], Sequence[RunningCommand]],
    ) -> None:
        self._store = store
        self._find_running = find_running

    def import_running(self, exclude_pids: set[int]) -> list[str]:
        imported: list[str] = []
        for server in self._find_running(exclude_pids):
            draft = parse_command(server.argv, "draft")
            profile_id = _slug(str(draft.flags.get("--alias") or draft.model.stem))
            profile = with_flag(replace(draft, id=profile_id), "--metrics", True)
            if not self._is_duplicate(profile_id, build_argv(profile)):
                self._store.save_new_version(profile)
            imported.append(profile_id)
        return imported

    def _is_duplicate(self, profile_id: str, argv: list[str]) -> bool:
        try:
            return build_argv(self._store.get(profile_id)) == argv
        except ProfileError:
            return False


def _slug(text: str) -> str:
    slug = _SLUG_INVALID.sub("-", text.lower()).strip("-")
    return slug[:_MAX_ID].rstrip("-") or "model"
