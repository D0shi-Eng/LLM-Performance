"""سجل التغييرات على القرص بصيغة JSON Lines: إضافة فقط، ولا يُعاد كتابة سطر قديم.

التراجع يُسجَّل كسطر حدث جديد، فيبقى التاريخ كاملًا حتى لو انقطع التيار أثناء الكتابة.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, replace
from pathlib import Path

from llmperf.domain.changes import Change
from llmperf.domain.tweaks import TweakValue


class JournalStore:
    def __init__(self, path: Path, now: Callable[[], float] = time.time) -> None:
        self._path = path
        self._now = now
        self._lock = threading.Lock()
        path.parent.mkdir(parents=True, exist_ok=True)

    def append(
        self,
        tweak: str,
        target: str,
        before: TweakValue,
        after: TweakValue,
        status: str,
        error: str | None = None,
        batch: str | None = None,
    ) -> Change:
        with self._lock:
            changes = self._load()
            change = Change(
                id=max((c.id for c in changes), default=0) + 1,
                tweak=tweak,
                target=target,
                before=before,
                after=after,
                at=self._now(),
                status=status,  # type: ignore[arg-type]
                error=error,
                batch=batch,
            )
            self._write_line({"change": asdict(change)})
            return change

    def mark_reverted(self, change_id: int) -> None:
        with self._lock:
            self._write_line({"reverted": change_id, "at": self._now()})

    def all(self) -> list[Change]:
        with self._lock:
            return self._load()

    def _write_line(self, record: dict[str, object]) -> None:
        with self._path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    def _load(self) -> list[Change]:
        if not self._path.exists():
            return []
        changes: dict[int, Change] = {}
        for line in self._path.read_text(encoding="utf-8").splitlines():
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                # سطر مبتور من انقطاع مفاجئ: يُتجاهل ولا يُفسد بقية السجل
                continue
            if "change" in record:
                change = Change(**record["change"])
                changes[change.id] = change
            elif record.get("reverted") in changes:
                old = changes[record["reverted"]]
                changes[old.id] = replace(old, status="reverted", reverted_at=record["at"])
        return sorted(changes.values(), key=lambda c: c.id)
