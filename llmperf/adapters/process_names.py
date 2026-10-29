"""أسماء البرامج العاملة الآن؛ يكفي وضع الألعاب لمعرفة إن كانت لعبة مسجلة تعمل."""

from __future__ import annotations

import psutil


def running_process_names() -> set[str]:
    return {name for proc in psutil.process_iter(["name"]) if (name := proc.info.get("name"))}
