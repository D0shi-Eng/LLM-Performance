"""مُشعِرات ويندوز: عبر أيقونة شريط المهام، أو السجل حين لا توجد نافذة."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Protocol

from llmperf.i18n.catalog import Catalog

_log = logging.getLogger(__name__)


class _TrayIcon(Protocol):
    def notify(self, message: str, title: str | None = None) -> None: ...


class TrayNotifier:
    def __init__(
        self,
        icon: Callable[[], _TrayIcon | None],
        catalog: Catalog,
        lang: Callable[[], str],
    ) -> None:
        self._icon = icon
        self._catalog = catalog
        self._lang = lang

    def notify(self, key: str, **params: object) -> None:
        lang = self._lang()
        message = self._catalog.translate(lang, key, **params)
        icon = self._icon()
        if icon is None:
            _log.warning("%s", message)
            return
        icon.notify(message, self._catalog.translate(lang, "app.title"))


class LogNotifier:
    def __init__(self, catalog: Catalog) -> None:
        self._catalog = catalog

    def notify(self, key: str, **params: object) -> None:
        _log.warning("%s", self._catalog.translate("en", key, **params))
