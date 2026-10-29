from llmperf.domain.tweaks import HIGH_PERFORMANCE
from tests.api.conftest import HEADERS


def post(env, path, body=None):
    return env.client.post(path, headers=HEADERS, json=body if body is not None else {})


def enable_helper(env):
    assert post(env, "/api/helper/enable").json() == {"started": True}
    assert env.client.get("/api/helper", headers=HEADERS).json() == {
        "installed": True,
        "running": True,
    }


def test_list_includes_every_catalog_entry_and_targets(env):
    items = env.client.get("/api/tweaks", headers=HEADERS).json()
    ids = {item["id"] for item in items}
    assert ids == {
        "power_plan",
        "game_mode",
        "hags",
        "gpu_power_limit",
        "startup_app",
        "process_priority",
    }
    startup = [i["target"] for i in items if i["id"] == "startup_app"]
    assert startup == ["user:Discord", "user:Steam", "machine:SecurityHealth"]


def test_user_level_apply_and_revert(env):
    change = post(
        env, "/api/tweaks/apply", {"tweak": "power_plan", "value": HIGH_PERFORMANCE}
    ).json()
    assert change["status"] == "applied"
    reverted = post(env, "/api/tweaks/revert", {"id": change["id"]}).json()
    assert reverted["id"] == change["id"]
    history = env.client.get("/api/tweaks/history", headers=HEADERS).json()
    assert history[0]["status"] == "reverted"


def test_admin_tweak_needs_the_helper(env):
    response = post(env, "/api/tweaks/apply", {"tweak": "hags", "value": True})
    assert (response.status_code, response.json()["error"]["code"]) == (409, "helper.unavailable")


def test_admin_tweak_after_enabling_helper(env):
    enable_helper(env)
    response = post(env, "/api/tweaks/apply", {"tweak": "gpu_power_limit", "value": 160})
    assert response.status_code == 200
    out_of_range = post(env, "/api/tweaks/apply", {"tweak": "gpu_power_limit", "value": 120})
    assert out_of_range.json()["error"] == {
        "code": "tweak.out_of_range",
        "params": {"tweak": "gpu_power_limit", "min": 150, "max": 180},
    }


def test_invalid_bodies_are_rejected(env):
    assert post(env, "/api/tweaks/apply", {"tweak": "hags"}).status_code == 422
    assert post(env, "/api/tweaks/revert", {"id": True}).status_code == 422
    bad = post(
        env, "/api/tweaks/apply", {"tweak": "process_priority", "target": "a/b", "value": "high"}
    )
    assert bad.json()["error"]["code"] == "tweak.invalid_target"


def test_revert_all_and_restore_point(env):
    enable_helper(env)
    post(env, "/api/tweaks/apply", {"tweak": "game_mode", "value": True})
    post(env, "/api/tweaks/apply", {"tweak": "hags", "value": True})
    assert post(env, "/api/tweaks/revert-all").json() == {"reverted": [2, 1]}
    assert post(env, "/api/tweaks/restore-point").json() == {"outcome": "created"}


def test_tweak_routes_require_token(env):
    assert env.client.get("/api/tweaks", headers={"Host": HEADERS["Host"]}).status_code == 401
