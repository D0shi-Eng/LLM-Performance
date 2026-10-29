"""تطبيق الأنماط: معاينة ما سيتغير، تطبيق العناصر كدفعة واحدة، والتراجع عن الدفعة.

عنصر يفشل لا يوقف بقية النمط؛ كل عنصر يُبلّغ عن نتيجته (طُبّق، بلا تغيير، أو رمز الخطأ).
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass

from llmperf.domain.presets import preset_items
from llmperf.domain.tweaks import TweakError, TweakValue, needs_admin, spec_of
from llmperf.services.tweak_service import TweakService


@dataclass(frozen=True)
class PresetPreview:
    tweak: str
    target: str
    value: TweakValue
    current: TweakValue
    needs_admin: bool
    will_change: bool
    error: str | None = None


@dataclass(frozen=True)
class PresetOutcome:
    tweak: str
    target: str
    value: TweakValue
    outcome: str  # applied | unchanged | رمز الخطأ


@dataclass(frozen=True)
class PresetResult:
    batch: str
    items: list[PresetOutcome]

    @property
    def applied(self) -> int:
        return sum(1 for item in self.items if item.outcome == "applied")


class PresetService:
    def __init__(
        self,
        tweaks: TweakService,
        new_batch: Callable[[str], str] = lambda preset: f"{preset}-{uuid.uuid4().hex[:8]}",
    ) -> None:
        self._tweaks = tweaks
        self._new_batch = new_batch

    def preview(self, preset_id: str) -> list[PresetPreview]:
        previews: list[PresetPreview] = []
        for item in preset_items(preset_id):
            admin = needs_admin(spec_of(item.tweak), item.target)
            try:
                current = self._tweaks.read(item.tweak, item.target)
            except TweakError as exc:
                previews.append(
                    PresetPreview(item.tweak, item.target, item.value, None, admin, False, exc.code)
                )
                continue
            previews.append(
                PresetPreview(
                    item.tweak, item.target, item.value, current, admin, current != item.value
                )
            )
        return previews

    def apply(self, preset_id: str) -> PresetResult:
        batch = self._new_batch(preset_id)
        outcomes: list[PresetOutcome] = []
        for item in preset_items(preset_id):
            try:
                self._tweaks.apply(item.tweak, item.target, item.value, batch)
                outcome = "applied"
            except TweakError as exc:
                outcome = "unchanged" if exc.code == "tweak.unchanged" else exc.code
            outcomes.append(PresetOutcome(item.tweak, item.target, item.value, outcome))
        return PresetResult(batch, outcomes)

    def revert(self, batch: str) -> tuple[list[int], list[int]]:
        return self._tweaks.revert_batch(batch)
