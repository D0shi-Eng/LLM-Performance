import time

from tests.api.conftest import HEADERS


def wait_for_runs(env, count, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        runs = env.client.get("/api/bench/runs", headers=HEADERS).json()
        if len(runs) >= count:
            return runs
        time.sleep(0.05)
    raise AssertionError("bench run never finished")


def test_external_bench_runs_and_is_listed(env):
    with env.client:
        response = env.client.post(
            "/api/bench/run",
            headers=HEADERS,
            json={"target": "external", "label": "baseline", "repeats": 2},
        )
        assert response.status_code == 202
        runs = wait_for_runs(env, 1)
    run = runs[0]
    assert (run["label"], run["status"]) == ("baseline", "completed")
    assert run["target_url"] == "http://127.0.0.1:8080"
    assert run["cases"][0]["gen_tps"]["median"] > 0
    assert run["skipped"] == [{"prompt_tokens": 16384, "gen_tokens": 256}]


def test_bench_refusal_is_returned_immediately(env):
    from llmperf.services.bench_lab import ServerInfo

    env.bench_info = ServerInfo(ready=True, n_ctx=16384, busy=2, build="b")
    response = env.client.post("/api/bench/run", headers=HEADERS, json={"target": "external"})
    assert response.status_code == 409
    assert response.json()["error"] == {"code": "bench.server_busy", "params": {"busy": 2}}


def test_owned_target_requires_running_managed_server(env):
    response = env.client.post("/api/bench/run", headers=HEADERS, json={"target": "owned"})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "bench.no_managed_server"


def test_invalid_repeats_rejected(env):
    response = env.client.post(
        "/api/bench/run", headers=HEADERS, json={"target": "external", "repeats": 99}
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "bench.invalid_request"


def test_compare_two_runs(env):
    with env.client:
        for label in ("a", "b"):
            env.client.post(
                "/api/bench/run",
                headers=HEADERS,
                json={"target": "external", "label": label, "repeats": 2},
            )
            wait_for_runs(env, 1 if label == "a" else 2)
    runs = env.client.get("/api/bench/runs", headers=HEADERS).json()
    body = env.client.get(
        f"/api/bench/compare?a={runs[1]['id']}&b={runs[0]['id']}", headers=HEADERS
    ).json()
    assert body["valid"] is True
    assert body["mismatches"] == []
    assert {c["gen_tps"] for c in body["cases"]} <= {"improved", "regressed", "no_difference"}


def test_compare_unknown_run_is_404(env):
    response = env.client.get("/api/bench/compare?a=1&b=2", headers=HEADERS)
    assert response.status_code == 404
