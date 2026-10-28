from llmperf.adapters.notifier import TrayNotifier
from llmperf.i18n.catalog import Catalog


class FakeIcon:
    def __init__(self):
        self.shown = []

    def notify(self, message, title=None):
        self.shown.append((message, title))


def test_tray_notifier_shows_translated_message_in_current_language():
    icon = FakeIcon()
    TrayNotifier(lambda: icon, Catalog(), lambda: "ar").notify("thermal.stop", temp_c=82)
    message, title = icon.shown[0]
    assert "82" in message and "أُوقف" in message
    assert title == "استوديو أداء النماذج"


def test_tray_notifier_without_icon_does_not_fail(caplog):
    TrayNotifier(lambda: None, Catalog(), lambda: "en").notify("thermal.warn", temp_c=76)
    assert "76" in caplog.text
