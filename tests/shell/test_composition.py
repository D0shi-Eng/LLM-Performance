from llmperf.shell.composition import build_app
from llmperf.shell.tray_holder import TrayHolder


def test_fake_app_builds_with_every_route(tmp_path, monkeypatch):
    # يكشف أي تبعية ناقصة في جذر التركيب قبل أن تظهر عند الإقلاع
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    app = build_app(fake=True, token="t", port=8765, tray=TrayHolder())
    paths = {route.path for route in app.routes}
    assert {"/api/profiles", "/api/servers/start", "/api/bench/run", "/ws"} <= paths
