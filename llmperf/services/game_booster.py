"""تعزيز تلقائي حول جلسة اللعب: نمط "ألعاب" عند بدء اللعبة، والتراجع عن دفعته بعد خروجها.

التعزيز دفعة عادية في السجل؛ فما يغيّره المستخدم يدويًا أثناء اللعب لا يُدهس عند الإنهاء.
"""

from __future__ import annotations

import asyncio
import logging

from llmperf.domain.games import session_action
from llmperf.domain.tweaks import TweakError
from llmperf.services.preset_service import PresetService

_log = logging.getLogger(__name__)
BOOST_PRESET = "gaming"


class GameBooster:
    def __init__(self, presets: PresetService) -> None:
        self._presets = presets
        self._active = False
        self._batch: str | None = None

    @property
    def active(self) -> bool:
        return self._active

    async def update(self, game: str | None) -> None:
        action = session_action(game, self._active)
        if action == "start":
            await self._start(game or "")
        elif action == "end":
            await self._end()

    async def _start(self, game: str) -> None:
        self._active = True
        result = await asyncio.to_thread(self._presets.apply, BOOST_PRESET)
        # لا شيء تغيّر (كل شيء مطبّق مسبقًا): لا دفعة نتراجع عنها لاحقًا
        self._batch = result.batch if result.applied else None
        _log.info("Boost for %s: %d change(s) in %s", game, result.applied, self._batch)

    async def _end(self) -> None:
        batch, self._batch, self._active = self._batch, None, False
        if batch is None:
            return
        try:
            reverted, skipped = await asyncio.to_thread(self._presets.revert, batch)
            _log.info("Boost ended: reverted %s, kept %s", reverted, skipped)
        except TweakError as exc:
            _log.warning("Could not undo boost %s: %s", batch, exc.code)
