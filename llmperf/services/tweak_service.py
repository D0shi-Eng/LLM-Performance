"""خدمة التحكم: تطبيق أي إعداد بضمانات السجل والتحقق والتراجع.

كل تغيير يمر بنفس المسار: تحقق من القيمة ← قراءة الأصل ← كتابة (محليًا أو عبر المساعد)
← قراءة للتأكد ← تسجيل. فشل التحقق يعيد الأصل ويُسجَّل كفشل، فلا يبقى الجهاز في حال مجهول.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass

from llmperf.domain.changes import (
    Change,
    batch_order,
    reapply_targets,
    revert_order,
    revertable,
)
from llmperf.domain.helper_protocol import HelperRequest
from llmperf.domain.ports import (
    BoundedDriver,
    ChangeJournal,
    EnumerableDriver,
    HelperChannel,
    TweakDriver,
)
from llmperf.domain.tweaks import (
    CATALOG,
    TweakError,
    TweakSpec,
    TweakValue,
    needs_admin,
    spec_of,
    validate,
)

_log = logging.getLogger(__name__)


@dataclass(frozen=True)
class TweakView:
    """حالة إعداد كما تعرضها الواجهة."""

    id: str
    category: str
    kind: str
    target: str
    value: TweakValue
    requires_admin: bool
    requires_reboot: bool
    choices: tuple[str, ...]
    bounds: tuple[int, int, int] | None
    error: str | None = None


class TweakService:
    def __init__(
        self,
        drivers: Mapping[str, TweakDriver],
        journal: ChangeJournal,
        helper: HelperChannel,
    ) -> None:
        self._drivers = drivers
        self._journal = journal
        self._helper = helper

    def list(self) -> list[TweakView]:
        views: list[TweakView] = []
        for spec in CATALOG.values():
            driver = self._drivers[spec.id]
            targets = driver.targets() if isinstance(driver, EnumerableDriver) else [""]
            bounds = driver.bounds() if isinstance(driver, BoundedDriver) else None
            views.extend(self._view(spec, driver, target, bounds) for target in targets)
        return views

    def history(self) -> list[Change]:
        return self._journal.all()

    def read(self, tweak: str, target: str) -> TweakValue:
        spec_of(tweak)
        return self._drivers[tweak].read(target)

    def apply(self, tweak: str, target: str, value: TweakValue, batch: str | None = None) -> Change:
        spec = spec_of(tweak)
        validate(spec, target, value)
        driver = self._drivers[tweak]
        before = driver.read(target)
        if before == value:
            raise TweakError("tweak.unchanged", tweak=tweak)
        try:
            self._write(spec, target, value)
        except TweakError as exc:
            self._journal.append(tweak, target, before, value, "failed", exc.code, batch)
            raise
        if driver.read(target) != value:
            self._restore_quietly(spec, target, before)
            self._journal.append(
                tweak, target, before, value, "failed", "tweak.verify_failed", batch
            )
            raise TweakError("tweak.verify_failed", tweak=tweak)
        change = self._journal.append(tweak, target, before, value, "applied", batch=batch)
        _log.info("Applied %s[%s]: %r -> %r", tweak, target, before, value)
        return change

    def revert(self, change_id: int) -> Change:
        change = revertable(self._journal.all(), change_id)
        spec = spec_of(change.tweak)
        validate(spec, change.target, change.before, restoring=True)
        self._write(spec, change.target, change.before)
        if self._drivers[change.tweak].read(change.target) != change.before:
            raise TweakError("tweak.verify_failed", tweak=change.tweak)
        self._journal.mark_reverted(change.id)
        _log.info("Reverted change %d (%s[%s])", change.id, change.tweak, change.target)
        return change

    def revert_all(self) -> list[int]:
        """من الأحدث للأقدم؛ يتوقف عند أول فشل حتى لا يُكمل على حال غير متوقعة."""
        reverted: list[int] = []
        for change in revert_order(self._journal.all()):
            self.revert(change.id)
            reverted.append(change.id)
        return reverted

    def revert_batch(self, batch: str) -> tuple[list[int], list[int]]:
        """يتراجع عن دفعة نمط كاملة؛ ما غيّره المستخدم بعدها يُترك ويُبلّغ عنه بدل دهسه."""
        reverted: list[int] = []
        skipped: list[int] = []
        for change in batch_order(self._journal.all(), batch):
            try:
                self.revert(change.id)
                reverted.append(change.id)
            except TweakError as exc:
                if exc.code != "change.superseded":
                    raise
                skipped.append(change.id)
        if not reverted and not skipped:
            raise TweakError("change.not_found", batch=batch)
        return reverted, skipped

    def reapply(self) -> int:
        """يعيد الإعدادات التي يمحوها إعادة تشغيل الجهاز (حد الطاقة) بعد جاهزية المساعد."""
        count = 0
        for change in reapply_targets(self._journal.all()):
            spec = spec_of(change.tweak)
            try:
                if self._drivers[change.tweak].read(change.target) != change.after:
                    self._write(spec, change.target, change.after)
                    count += 1
            except TweakError as exc:
                _log.warning("Reapply of %s failed: %s", change.tweak, exc.code)
        return count

    def create_restore_point(self) -> str:
        response = self._helper.call(HelperRequest("restore_point"))
        if not response.ok:
            raise TweakError(response.code or "restore_point.failed", **response.params)
        return str(response.params.get("outcome", "created"))

    def _view(
        self,
        spec: TweakSpec,
        driver: TweakDriver,
        target: str,
        bounds: tuple[int, int, int] | None,
    ) -> TweakView:
        value: TweakValue = None
        error: str | None = None
        try:
            value = driver.read(target)
        except TweakError as exc:
            error = exc.code
        return TweakView(
            id=spec.id,
            category=spec.category,
            kind=spec.kind,
            target=target,
            value=value,
            requires_admin=needs_admin(spec, target),
            requires_reboot=spec.requires_reboot,
            choices=spec.choices,
            bounds=bounds,
            error=error,
        )

    def _write(self, spec: TweakSpec, target: str, value: TweakValue) -> None:
        if needs_admin(spec, target):
            response = self._helper.call(HelperRequest("write", spec.id, target, value))
            if not response.ok:
                raise TweakError(response.code or "helper.unavailable", **response.params)
            return
        try:
            self._drivers[spec.id].write(target, value)
        except OSError as exc:
            raise TweakError("tweak.write_failed", reason=str(exc)) from exc

    def _restore_quietly(self, spec: TweakSpec, target: str, before: TweakValue) -> None:
        try:
            self._write(spec, target, before)
        except TweakError as exc:
            _log.error(
                "Could not restore %s[%s] after failed verify: %s", spec.id, target, exc.code
            )
