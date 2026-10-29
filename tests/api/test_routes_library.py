import time

from tests.api.conftest import HEADERS


def get(env, path):
    return env.client.get(path, headers=HEADERS)


def test_search_and_files_with_fit(env):
    models = get(env, "/api/library/search?q=qwen").json()
    assert models[0]["id"] == "unsloth/Qwen3-30B-A3B-GGUF"
    files = get(env, "/api/library/files?repo=unsloth/Qwen3-30B-A3B-GGUF").json()
    assert [(f["path"], f["fit"]) for f in files] == [
        ("model-Q4_K_M.gguf", "fits"),
        ("model-Q8_0.gguf", "tight"),
        ("model-BF16.gguf", "too_big"),
    ]


def test_bad_inputs_map_to_clear_codes(env):
    assert get(env, "/api/library/search?q=a").json()["error"]["code"] == "library.invalid_query"
    assert (
        get(env, "/api/library/files?repo=../x").json()["error"]["code"] == "library.invalid_repo"
    )
    missing = get(env, "/api/library/files?repo=missing/model")
    assert (missing.status_code, missing.json()["error"]["code"]) == (502, "library.repo_not_found")


def test_download_completes_with_profile(env):
    body = {"repo": "unsloth/Qwen3-30B-A3B-GGUF", "path": "model-Q4_K_M.gguf"}
    started = env.client.post("/api/library/download", headers=HEADERS, json=body).json()
    assert started["status"] == "downloading"
    for _ in range(100):
        state = get(env, "/api/library/download").json()
        if state["status"] != "downloading":
            break
        time.sleep(0.01)
    assert (state["status"], state["profile_id"]) == ("done", "model-q4-k-m")


def test_download_rejects_files_outside_the_repo_listing(env):
    body = {"repo": "unsloth/Qwen3-30B-A3B-GGUF", "path": "../../windows/evil.gguf"}
    response = env.client.post("/api/library/download", headers=HEADERS, json=body)
    assert response.json()["error"]["code"] == "library.file_not_found"
