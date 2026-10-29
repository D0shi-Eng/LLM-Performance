from tests.api.conftest import HEADERS


def post(env, path, body):
    return env.client.post(path, headers=HEADERS, json=body)


def test_presets_preview_lists_all_three(env):
    presets = env.client.get("/api/presets", headers=HEADERS).json()
    assert [p["id"] for p in presets] == ["gaming", "ai", "privacy"]
    gaming = presets[0]["items"]
    assert any(item["tweak"] == "power_plan" and item["will_change"] for item in gaming)


def test_apply_then_undo_preset(env):
    env.client.post("/api/helper/enable", headers=HEADERS, json={})
    env.client.get("/api/helper", headers=HEADERS)
    result = post(env, "/api/presets/apply", {"id": "privacy"}).json()
    assert result["applied"] > 0
    undo = post(env, "/api/presets/revert", {"batch": result["batch"]}).json()
    assert len(undo["reverted"]) == result["applied"]
    assert undo["skipped"] == []


def test_bad_requests(env):
    assert (
        post(env, "/api/presets/apply", {"id": "turbo"}).json()["error"]["code"] == "preset.unknown"
    )
    assert post(env, "/api/presets/apply", {}).status_code == 422
    assert post(env, "/api/presets/revert", {"batch": "x"}).status_code == 409
