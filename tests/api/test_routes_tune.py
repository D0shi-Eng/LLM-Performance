import time

from tests.api.conftest import HEADERS


def wait_for_report(env, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        report = env.client.get("/api/tune/status", headers=HEADERS).json()
        if report and not report["running"]:
            return report
        time.sleep(0.05)
    raise AssertionError("tuning never finished")


def test_tune_runs_all_trials_and_reports(env):
    env.seed_profile()
    with env.client:
        response = env.client.post(
            "/api/tune/run", headers=HEADERS, json={"id": "bonsai2-27b", "max_trials": 3}
        )
        assert response.status_code == 202
        report = wait_for_report(env)
    assert [t["name"] for t in report["trials"]] == ["baseline", "ub-1024", "ub-2048"]
    assert all(t["status"] == "measured" for t in report["trials"])
    assert report["recommended"] in {"baseline", "ub-1024", "ub-2048"}


def test_apply_measured_candidate_creates_version(env):
    env.seed_profile()
    with env.client:
        env.client.post(
            "/api/tune/run", headers=HEADERS, json={"id": "bonsai2-27b", "max_trials": 2}
        )
        wait_for_report(env)
        saved = env.client.post("/api/tune/apply", headers=HEADERS, json={"name": "ub-1024"}).json()
    assert saved["version"] == 2
    assert saved["flags"]["-ub"] == 1024


def test_tune_refused_when_port_taken(env):
    env.seed_profile()
    env.world.port_taken_by = "ollama.exe"
    response = env.client.post("/api/tune/run", headers=HEADERS, json={"id": "bonsai2-27b"})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "server.port_in_use"


def test_invalid_trial_count(env):
    env.seed_profile()
    response = env.client.post(
        "/api/tune/run", headers=HEADERS, json={"id": "bonsai2-27b", "max_trials": 9}
    )
    assert response.status_code == 422


def test_draft_model_must_be_an_existing_absolute_gguf(env, tmp_path):
    env.seed_profile()
    for draft in ["draft.gguf", str(tmp_path / "missing.gguf"), str(tmp_path / "notes.txt"), 5]:
        response = env.client.post(
            "/api/tune/run", headers=HEADERS, json={"id": "bonsai2-27b", "draft_model": draft}
        )
        assert response.json()["error"]["code"] == "tune.invalid_draft", draft


def test_draft_model_becomes_a_measured_candidate(env, tmp_path):
    env.seed_profile()
    draft = tmp_path / "draft-0.6b.gguf"
    draft.write_bytes(b"GGUF" + b"\0" * 64)
    with env.client:
        env.client.post(
            "/api/tune/run",
            headers=HEADERS,
            json={"id": "bonsai2-27b", "max_trials": 8, "draft_model": str(draft)},
        )
        report = wait_for_report(env)
    trials = {t["name"]: t for t in report["trials"]}
    assert trials["draft"]["flags"]["-md"] == str(draft)
