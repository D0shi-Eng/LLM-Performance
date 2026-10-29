import subprocess

from llmperf.adapters.discovery import DiscoveredServer
from llmperf.domain.advisor import BALANCED_PLAN, HIGH_PERFORMANCE_PLAN
from llmperf.services.advisor_service import AdvisorService, MachineFacts
from tests.domain.test_telemetry import make_sample


def server(port, kind, loaded=(), models=("m",)):
    return DiscoveredServer(
        f"http://127.0.0.1:{port}", port, kind, "p", 1, list(models), list(loaded), None
    )


class World:
    def __init__(self):
        self.plan = BALANCED_PLAN
        self.reads = 0
        self.switched = []
        self.found = []
        self.fail = False

    def facts(self):
        self.reads += 1
        if self.fail:
            raise subprocess.TimeoutExpired("powershell", 10)
        return MachineFacts(
            power_plan=self.plan, ram_configured_mhz=4800, ram_part="AX5U6000C3616G-DTLAB"
        )

    def switch(self, guid):
        self.switched.append(guid)
        self.plan = guid
        return True

    def service(self, now=lambda: 0.0):
        return AdvisorService(
            latest=lambda: make_sample(),
            discovered=lambda: self.found,
            watched=lambda: "http://127.0.0.1:8080",
            read_facts=self.facts,
            set_power_plan=self.switch,
            now=now,
        )


def test_advice_includes_machine_facts():
    codes = [a.code for a in World().service().advice()]
    assert "power.balanced_plan" in codes and "ram.below_rated" in codes


def test_facts_are_cached_for_a_minute():
    world, clock = World(), [0.0]
    service = world.service(now=lambda: clock[0])
    service.advice()
    service.advice()
    clock[0] = 61.0
    service.advice()
    assert world.reads == 2


def test_competing_servers_exclude_the_watched_one_and_idle_ollama():
    world = World()
    world.found = [
        server(8080, "llama.cpp"),
        server(11434, "ollama", loaded=["qwen3:8b"]),
        server(11435, "ollama", loaded=[]),
        server(1234, "lm-studio"),
    ]
    advice = {a.code: a for a in world.service().advice()}
    assert (
        advice["servers.competing"].params["servers"]
        == "ollama :11434 (qwen3:8b)، lm-studio :1234 (m)"
    )


def test_apply_power_plan_switches_and_refreshes():
    world = World()
    service = world.service()
    assert service.apply("power_plan_high") is True
    assert world.switched == [HIGH_PERFORMANCE_PLAN]
    assert "power.balanced_plan" not in [a.code for a in service.advice()]


def test_unknown_action_is_rejected():
    import pytest

    with pytest.raises(ValueError):
        World().service().apply("format_disk")


def test_slow_system_query_never_breaks_advice():
    # خلل حقيقي: Get-CimInstance تجاوز 10 ثوانٍ عند الإقلاع فأعاد /api/advisor خطأ 500
    world, clock = World(), [0.0]
    world.fail = True
    service = world.service(now=lambda: clock[0])
    codes = [a.code for a in service.advice()]
    assert "power.balanced_plan" not in codes
    world.fail = False
    assert "power.balanced_plan" in [a.code for a in service.advice()]


def test_failed_refresh_keeps_last_known_facts():
    world, clock = World(), [0.0]
    service = world.service(now=lambda: clock[0])
    service.advice()
    world.fail = True
    clock[0] = 61.0
    assert "ram.below_rated" in [a.code for a in service.advice()]
