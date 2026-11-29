"""قواعد وضع الألعاب: التعرف على لعبة تعمل، ومتى نُخلي ذاكرة الكرت من النموذج ومتى نعيده."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Literal

EXE_NAME = re.compile(r"^[\w.-]{1,64}\.exe\Z", re.IGNORECASE)
MAX_GAMES = 50
CAPTURE_MIN_S = 5
CAPTURE_MAX_S = 120

VramAction = Literal["free", "restore"]
SessionAction = Literal["start", "end"]

# برامج ترسم على الكرت لكنها ليست ألعابًا؛ لا تُقترح أبدًا كألعاب
NOT_GAMES = frozenset(
    name.lower()
    for name in (
        "dwm.exe",
        "explorer.exe",
        "csrss.exe",
        "searchhost.exe",
        "startmenuexperiencehost.exe",
        "shellexperiencehost.exe",
        "textinputhost.exe",
        "applicationframehost.exe",
        "systemsettings.exe",
        "lockapp.exe",
        "chrome.exe",
        "msedge.exe",
        "msedgewebview2.exe",
        "firefox.exe",
        "brave.exe",
        "opera.exe",
        "discord.exe",
        "steam.exe",
        "steamwebhelper.exe",
        "epicgameslauncher.exe",
        "nvidia overlay.exe",
        "nvidia app.exe",
        "nvcontainer.exe",
        "python.exe",
        "pythonw.exe",
        "llama-server.exe",
        "ollama.exe",
        "ollama app.exe",
        "lm studio.exe",
        "code.exe",
        "claude.exe",
        "obs64.exe",
        "spotify.exe",
        "teams.exe",
        "ms-teams.exe",
        "slack.exe",
        "widgets.exe",
        "phoneexperiencehost.exe",
    )
)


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


@dataclass(frozen=True)
class GpuProcess:
    name: str
    path: str
    gpu_util_pct: int


# مجلدات مكتبات الألعاب المعروفة؛ برنامج منها لعبة غالبًا حتى لو كان خاملًا الآن
_GAME_FOLDERS = (
    "/steamapps/common/",
    "/epic games/",
    "/xboxgames/",
    "/gog galaxy/games/",
    "/riot games/",
    "/ubisoft game launcher/games/",
    "/ea games/",
    "/battle.net/",
)
BUSY_GPU_PCT = 10


def game_candidates(processes: Iterable[GpuProcess], known: Sequence[str]) -> list[str]:
    """برامج ترسم على الكرت وتبدو ألعابًا: من مكتبة ألعاب، أو تشغل الكرت فعلًا."""
    registered = {game.lower() for game in known}
    found: dict[str, str] = {}
    for proc in processes:
        # المسار يُوحَّد بشرطات أمامية حتى تكون المقارنة بلا هروب
        key, path = proc.name.lower(), proc.path.lower().replace("\\", "/")
        if not is_exe_name(proc.name) or key in NOT_GAMES or key in registered:
            continue
        if "/windows/" in path:
            continue
        if any(folder in path for folder in _GAME_FOLDERS) or proc.gpu_util_pct >= BUSY_GPU_PCT:
            found.setdefault(key, proc.name)
    return sorted(found.values(), key=str.lower)


def session_action(game: str | None, active: bool) -> SessionAction | None:
    """بداية جلسة لعب عند ظهور لعبة، ونهايتها عند غيابها؛ لا شيء إن لم يتغير الحال."""
    if game and not active:
        return "start"
    if not game and active:
        return "end"
    return None
