"""قواعد وضع الألعاب: التعرف على لعبة تعمل، ومتى نُخلي ذاكرة الكرت من النموذج ومتى نعيده."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from typing import Literal

EXE_NAME = re.compile(r"^[\w.-]{1,64}\.exe$", re.IGNORECASE)
MAX_GAMES = 50
CAPTURE_MIN_S = 5
CAPTURE_MAX_S = 120

VramAction = Literal["free", "restore"]


def is_exe_name(name: object) -> bool:
    return isinstance(name, str) and bool(EXE_NAME.match(name))


def running_game(process_names: Iterable[str], games: Sequence[str]) -> str | None:
    """أول لعبة من القائمة تعمل الآن (بلا تفريق بين الأحرف كما في ويندوز)."""
    running = {name.lower() for name in process_names}
    return next((game for game in games if game.lower() in running), None)


def vram_action(game: str | None, freed: bool, model_running: bool) -> VramAction | None:
    """إخلاء عند بدء لعبة والنموذج المُدار يعمل؛ إعادة بعد خروج اللعبة إن كنا أخليناه نحن."""
    if game and model_running and not freed:
        return "free"
    if not game and freed:
        return "restore"
    return None
