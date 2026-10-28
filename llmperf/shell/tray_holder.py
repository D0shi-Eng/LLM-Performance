"""حامل أيقونة شريط المهام: تُنشأ مع النافذة بعد بناء التطبيق، ويقرأها المُشعِر عند الحاجة."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TrayHolder:
    icon: object | None = None
