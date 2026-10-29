from llmperf.domain.games import GpuProcess
from tests.api.conftest import HEADERS


def put(env, body):
    return env.client.put("/api/games", headers=HEADERS, json=body)


def enable_helper(env):
    env.client.post("/api/helper/enable", headers=HEADERS, json={})
    assert env.client.get("/api/helper", headers=HEADERS).json()["running"] is True


def test_games_list_and_vram_switch_are_saved(env):
    state = put(env, {"games": ["cs2.exe", "eldenring.exe"], "free_vram": True}).json()
    assert (state["games"], state["free_vram"]) == (["cs2.exe", "eldenring.exe"], True)
    assert env.settings.load().games == ("cs2.exe", "eldenring.exe")
    # تحديث جزئي لا يمس اللغة أو الحرارة
    assert env.settings.load().stop_temp_c == 80


def test_invalid_games_are_rejected(env):
    assert put(env, {"games": ["not a game"]}).status_code == 422
    assert put(env, {"free_vram": "yes"}).status_code == 422


async def test_running_game_is_reported(env):
    put(env, {"games": ["cs2.exe"]})
    env.processes.add("CS2.exe")
    await env.context.games.tick()
    assert env.client.get("/api/games", headers=HEADERS).json()["running"] == "cs2.exe"


def test_capture_needs_helper_then_produces_stats(env):
    body = {"process": "cs2.exe", "seconds": 10}
    refused = env.client.post("/api/games/capture", headers=HEADERS, json=body)
    assert (refused.status_code, refused.json()["error"]["code"]) == (409, "helper.unavailable")
    enable_helper(env)
    started = env.client.post("/api/games/capture", headers=HEADERS, json=body).json()
    sessions = env.client.get("/api/games/sessions", headers=HEADERS).json()
    assert sessions[0]["file"] == started["file"]
    assert sessions[0]["state"] == "ready"
    assert sessions[0]["stats"]["avg_fps"] > 100
    assert sessions[0]["stats"]["low_1_fps"] < sessions[0]["stats"]["avg_fps"]


def test_capture_validation(env):
    enable_helper(env)
    short = env.client.post(
        "/api/games/capture", headers=HEADERS, json={"process": "cs2.exe", "seconds": 1}
    )
    assert short.json()["error"]["code"] == "capture.invalid_duration"
    bad = env.client.post("/api/games/capture", headers=HEADERS, json={"process": 5, "seconds": 9})
    assert bad.status_code == 422


def test_candidates_come_from_gpu_processes(env):
    put(env, {"games": ["eldenring.exe"]})
    env.gpu_processes = [
        GpuProcess("cs2.exe", r"D:\steamapps\common\CS2\cs2.exe", 0),
        GpuProcess("eldenring.exe", r"D:\steamapps\common\ER\eldenring.exe", 80),
        GpuProcess("dwm.exe", r"C:\Windows\System32\dwm.exe", 20),
    ]
    assert env.client.get("/api/games/candidates", headers=HEADERS).json() == ["cs2.exe"]


async def test_boost_switch_applies_and_undoes_gaming_preset(env):
    state = put(env, {"games": ["cs2.exe"], "boost": True}).json()
    assert state["boost"] is True
    env.processes.add("cs2.exe")
    await env.context.games.tick()
    assert env.client.get("/api/games", headers=HEADERS).json()["boosted"] is True
    env.processes.discard("cs2.exe")
    await env.context.games.tick()
    assert env.client.get("/api/games", headers=HEADERS).json()["boosted"] is False


def test_session_detail_and_unknown_session(env):
    enable_helper(env)
    started = env.client.post(
        "/api/games/capture", headers=HEADERS, json={"process": "cs2.exe", "seconds": 10}
    ).json()
    detail = env.client.get(f"/api/games/sessions/{started['file']}", headers=HEADERS).json()
    assert detail["session"]["state"] == "ready"
    assert len(detail["series_ms"]) == 600
    assert detail["curve"][0][0] == 50.0
    missing = env.client.get("/api/games/sessions/nope.csv", headers=HEADERS)
    assert (missing.status_code, missing.json()["error"]["code"]) == (404, "capture.not_found")
