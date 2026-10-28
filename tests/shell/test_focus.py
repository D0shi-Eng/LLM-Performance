from llmperf.shell.focus import focus_window

SW_RESTORE = 9
SW_SHOW = 5


class FakeUser32:
    def __init__(self, hwnd=0, iconic=False, refuse_foreground=False):
        self.hwnd = hwnd
        self.iconic = iconic
        self.refuse_foreground = refuse_foreground
        self.calls: list[tuple] = []

    def FindWindow(self, cls, title):
        self.calls.append(("find", title))
        return self.hwnd

    def IsIconic(self, hwnd):
        return self.iconic

    def ShowWindow(self, hwnd, cmd):
        self.calls.append(("show", cmd))

    def SetForegroundWindow(self, hwnd):
        if self.refuse_foreground:
            raise OSError("foreground lock")
        self.calls.append(("front", hwnd))


def test_no_window_returns_false():
    user32 = FakeUser32(hwnd=0)
    assert focus_window("LLM Performance Studio", user32) is False
    assert user32.calls == [("find", "LLM Performance Studio")]


def test_hidden_window_is_shown_and_brought_forward():
    user32 = FakeUser32(hwnd=77)
    assert focus_window("LLM Performance Studio", user32) is True
    assert ("show", SW_SHOW) in user32.calls
    assert user32.calls[-1] == ("front", 77)


def test_minimized_window_is_restored():
    user32 = FakeUser32(hwnd=77, iconic=True)
    focus_window("LLM Performance Studio", user32)
    assert ("show", SW_RESTORE) in user32.calls


def test_foreground_refusal_is_not_fatal():
    # ويندوز قد يمنع سحب التركيز؛ النافذة تبقى ظاهرة ولا ينهار التشغيل الثاني
    assert focus_window("x", FakeUser32(hwnd=5, refuse_foreground=True)) is True
