"""استيراد خوادم llama الجارية كملفات إعدادات، مع تفعيل --metrics.

الاستيراد يقرأ أمر العملية فقط ولا يلمسها؛ ونفس الأمر لا يُنشئ نسخة مكررة.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from llmperf.domain.ports import ProfileRepository
from llmperf.domain.profile import ProfileError, build_argv, parse_command, with_flag

_SLUG_INVALID = re.compile(r"[^a-z0-9]+")
_MAX_ID = 48


class RunningCommand:
    """ما يحتاجه المستورد من العملية الجارية."""

    argv: list[str]


@dataclass(frozen=True)
class Skipped:
    pid: int
    reason: str


@dataclass(frozen=True)
class ImportResult:
    imported: list[str]
    skipped: list[Skipped]


class ProfileImporter:
    def __init__(
        self,
        store: ProfileRepository,
        find_running: Callable[[set[int]], Sequence[RunningCommand]],
    ) -> None:
        self._store = store
        self._find_running = find_running

    def import_running(self, exclude_pids: set[int]) -> list[str]:
        return self.import_running_detailed(exclude_pids).imported

    def import_running_detailed(self, exclude_pids: set[int]) -> ImportResult:
        """كل خادم يُعالج وحده؛ خادم غير قابل للاستيراد يُتخطى مع سببه ولا يوقف الباقي."""
        imported: list[str] = []
        skipped: list[Skipped] = []
        for server in self._find_running(exclude_pids):
            try:
                imported.append(self._import_one(server.argv))
            except (ValueError, ProfileError) as exc:
                reason = exc.code if isinstance(exc, ProfileError) else str(exc)
                skipped.append(Skipped(pid=getattr(server, "pid", 0), reason=reason))
        return ImportResult(imported, skipped)

    def _import_one(self, argv: list[str]) -> str:
        draft = parse_command(argv, "draft")
        profile_id = _slug(str(draft.flags.get("--alias") or draft.model.stem))
        profile = with_flag(replace(draft, id=profile_id), "--metrics", True)
        if not self._is_duplicate(profile_id, build_argv(profile)):
            self._store.save_new_version(profile)
        return profile_id

    def _is_duplicate(self, profile_id: str, argv: list[str]) -> bool:
        try:
            return build_argv(self._store.get(profile_id)) == argv
        except ProfileError:
            return False


def _slug(text: str) -> str:
    slug = _SLUG_INVALID.sub("-", text.lower()).strip("-")[:_MAX_ID].rstrip("-")
    if slug:
        return slug
    # اسم بلا حروف لاتينية (عربي مثلًا): بصمة ثابتة من الاسم حتى لا تندمج نماذج مختلفة
    return f"model-{hashlib.sha256(text.encode()).hexdigest()[:8]}"
