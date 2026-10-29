"""مراقب الألعاب: عند بدء لعبة مسجلة يُخلي ذاكرة الكرت من النموذج المُدار، ويعيده بعد خروجها.

لا يلمس أبدًا خادمًا لم تشغّله الأداة؛ ويعيد نفس الملف بنفس الإصدار الذي أوقفه.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass

from llmperf.domain.games import GpuProcess, game_candidates, running_game, vram_action
from llmperf.domain.ports import ProfileRepository
from llmperf.domain.profile import ProfileError
from llmperf.services.game_booster import GameBooster
from llmperf.services.server_supervisor import ServerSupervisor, StartRefused, SupervisorState

_log = logging.getLogger(__name__)

POLL_S = 5.0
_RUNNING = {SupervisorState.LOADING, SupervisorState.READY}


@dataclass(frozen=True)
class GameSettings:
    games: tuple[str, ...]
    free_vram: bool
    boost: bool = False


@dataclass(frozen=True)
class GameStatus:
    game: str | None
    freed_profile: str | None
    boosted: bool = False


class GameWatcher:
    def __init__(
        self,
        supervisor: ServerSupervisor,
        profiles: ProfileRepository,
        settings: Callable[[], GameSettings],
        process_names: Callable[[], set[str]],
        sleep: Callable[[float], object] = asyncio.sleep,
        booster: GameBooster | None = None,
        gpu_processes: Callable[[], list[GpuProcess]] = lambda: [],
    ) -> None:
        self._booster = booster
        self._gpu_processes = gpu_processes
        self._supervisor = supervisor
        self._profiles = profiles
        self._settings = settings
        self._process_names = process_names
        self._sleep = sleep
        self._game: str | None = None
        self._freed: tuple[str, int] | None = None

    def status(self) -> GameStatus:
        boosted = self._booster.active if self._booster else False
        return GameStatus(self._game, self._freed[0] if self._freed else None, boosted)

    def candidates(self) -> list[str]:
        """ألعاب مقترحة من البرامج التي ترسم على الكرت الآن."""
        return game_candidates(self._gpu_processes(), self._settings().games)

    async def tick(self) -> None:
        settings = self._settings()
        names = await asyncio.to_thread(self._process_names)
        self._game = running_game(names, settings.games)
        snapshot = self._supervisor.snapshot()
        model_running = snapshot.state in _RUNNING and snapshot.profile_id is not None
        # إيقاف الميزة أثناء اللعب يعيد النموذج كما لو انتهت اللعبة
        trigger = self._game if settings.free_vram else None
        action = vram_action(trigger, self._freed is not None, model_running)
        if action == "free":
            await self._free(snapshot.profile_id or "", snapshot.version or 0)
        elif action == "restore":
            await self._restore()
        if self._booster is not None:
            await self._booster.update(self._game if settings.boost else None)

    async def run(self) -> None:
        while True:
            try:
                await self.tick()
            except Exception:
                # المراقبة لا تتوقف بسبب دورة فاشلة واحدة
                _log.exception("Game watcher tick failed")
            await self._sleep(POLL_S)

    async def _free(self, profile_id: str, version: int) -> None:
        _log.info(
            "Game %s started: unloading %s v%d to free GPU memory", self._game, profile_id, version
        )
        self._freed = (profile_id, version)
        await self._supervisor.stop()

    async def _restore(self) -> None:
        assert self._freed is not None
        profile_id, version = self._freed
        self._freed = None
        try:
            profile = await asyncio.to_thread(self._profiles.get, profile_id, version)
            await self._supervisor.start(profile)
            _log.info("Game closed: reloaded %s v%d", profile_id, version)
        except (StartRefused, ProfileError) as exc:
            _log.warning("Could not reload %s after the game: %s", profile_id, exc.code)
