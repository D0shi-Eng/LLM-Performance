"""سجل التغييرات: ما الذي تغيّر، وما الذي يمكن التراجع عنه الآن، وبأي ترتيب.

القاعدة: لكل إعداد (معرّف + هدف) سلسلة تغييرات؛ التراجع يبدأ دائمًا من الأحدث في السلسلة،
فالتراجع عن السلسلة كاملة يعيد القيمة الأصلية التي كانت قبل أول تغيير.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from llmperf.domain.tweaks import TweakError, TweakValue

Status = Literal["applied", "failed", "reverted"]

# إعدادات لا تبقى بعد إعادة تشغيل الجهاز أو التعريف فتُعاد عند بدء المساعد
_NON_PERSISTENT = frozenset({"gpu_power_limit"})


@dataclass(frozen=True)
class Change:
    id: int
    tweak: str
    target: str
    before: TweakValue
    after: TweakValue
    at: float
    status: Status
    reverted_at: float | None = None
    error: str | None = None
    # دفعة واحدة = تطبيق نمط كامل؛ يُتراجع عنها معًا
    batch: str | None = None

    @property
    def key(self) -> tuple[str, str]:
        return self.tweak, self.target


def revertable(changes: Sequence[Change], change_id: int) -> Change:
    """يرجع التغيير إن جاز التراجع عنه الآن، وإلا يرفع السبب."""
    found = next((c for c in changes if c.id == change_id), None)
    if found is None:
        raise TweakError("change.not_found", id=change_id)
    if found.status == "reverted":
        raise TweakError("change.already_reverted", id=change_id)
    if found.status != "applied":
        raise TweakError("change.not_applied", id=change_id)
    newest = _newest_active_by_key(changes)[found.key]
    if newest.id != found.id:
        raise TweakError("change.superseded", id=change_id, newer=newest.id)
    return found


def revert_order(changes: Sequence[Change]) -> list[Change]:
    """كل التغييرات الفعالة من الأحدث للأقدم؛ تنفيذها بالترتيب يعيد الجهاز لحاله الأصلي."""
    return sorted((c for c in changes if c.status == "applied"), key=lambda c: c.id, reverse=True)


def batch_order(changes: Sequence[Change], batch: str) -> list[Change]:
    """تغييرات الدفعة الفعالة من الأحدث للأقدم."""
    return [c for c in revert_order(changes) if c.batch == batch]


def latest_active(changes: Sequence[Change]) -> list[Change]:
    return sorted(_newest_active_by_key(changes).values(), key=lambda c: c.id)


def reapply_targets(changes: Sequence[Change]) -> list[Change]:
    return [c for c in latest_active(changes) if c.tweak in _NON_PERSISTENT]


def _newest_active_by_key(changes: Sequence[Change]) -> dict[tuple[str, str], Change]:
    newest: dict[tuple[str, str], Change] = {}
    for item in changes:
        if item.status == "applied" and (item.key not in newest or item.id > newest[item.key].id):
            newest[item.key] = item
    return newest
