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
