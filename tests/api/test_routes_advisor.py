from tests.api.conftest import HEADERS


def test_advisor_lists_advice(env):
    body = env.client.get("/api/advisor", headers=HEADERS).json()
    codes = [item["code"] for item in body]
    assert "power.balanced_plan" in codes
    assert {"code", "severity", "params", "action"} <= set(body[0])


def test_apply_power_plan_returns_refreshed_advice(env):
    body = env.client.post(
        "/api/advisor/apply", headers=HEADERS, json={"action": "power_plan_high"}
    ).json()
    assert "power.balanced_plan" not in [item["code"] for item in body]
    assert env.power_switches == ["8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"]


def test_unknown_action_rejected(env):
    response = env.client.post("/api/advisor/apply", headers=HEADERS, json={"action": "rm -rf"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "advisor.unknown_action"
