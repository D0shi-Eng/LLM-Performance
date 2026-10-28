from tests.api.conftest import HEADERS


def test_list_profiles_returns_latest_versions(env):
    env.seed_profile()
    body = env.client.get("/api/profiles", headers=HEADERS).json()
    assert [(p["id"], p["version"]) for p in body] == [("bonsai2-27b", 1)]
    assert body[0]["flags"] == {"-c": 16384}


def test_get_profile_includes_argv_and_fit(env):
    env.seed_profile()
    body = env.client.get("/api/profiles/bonsai2-27b", headers=HEADERS).json()
    assert body["argv"][:2] == ["llama-server.exe", "-m"]
    assert body["fit"]["estimate"]["kv_mb"] == 1024  # f16 الافتراضي عند غياب --cache-type
    assert body["fit"]["fits"] is True
    assert body["fit"]["free_mb"] == 16311 - 300 - 1024


def test_get_unknown_profile_is_404(env):
    response = env.client.get("/api/profiles/ghost", headers=HEADERS)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "profile.not_found"


def test_create_profile_then_conflict(env):
    payload = {
        "id": "qwen",
        "binary": "llama-server.exe",
        "model": str(env.model),
        "port": 8091,
        "flags": {"-c": 8192, "--metrics": True},
    }
    assert env.client.post("/api/profiles", headers=HEADERS, json=payload).status_code == 201
    again = env.client.post("/api/profiles", headers=HEADERS, json=payload)
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "profile.exists"


def test_create_profile_with_missing_model_rejected(env):
    payload = {"id": "qwen", "binary": "s.exe", "model": "C:/nope.gguf", "flags": {}}
    response = env.client.post("/api/profiles", headers=HEADERS, json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "profile.model_missing"


def test_create_profile_rejects_bad_flag_value(env):
    payload = {"id": "qwen", "binary": "s.exe", "model": str(env.model), "flags": {"-c": [1]}}
    response = env.client.post("/api/profiles", headers=HEADERS, json=payload)
    assert response.json()["error"]["code"] == "profile.invalid"


def test_update_profile_creates_new_version(env):
    env.seed_profile()
    current = env.client.get("/api/profiles/bonsai2-27b", headers=HEADERS).json()
    current["flags"]["-c"] = 32768
    response = env.client.put("/api/profiles/bonsai2-27b", headers=HEADERS, json=current)
    assert response.json()["version"] == 2
    assert env.profiles.versions("bonsai2-27b") == [1, 2]


def test_import_running_server(env):
    from llmperf.adapters.process_scan import RunningServer

    env.running = [
        RunningServer(
            pid=11200, argv=["llama-server.exe", "-m", str(env.model), "--alias", "bonsai-2-27b"]
        )
    ]
    response = env.client.post("/api/profiles/import-running", headers=HEADERS)
    assert response.json() == {"ids": ["bonsai-2-27b"], "skipped": []}
    assert env.profiles.get("bonsai-2-27b").flags["--metrics"] is True
