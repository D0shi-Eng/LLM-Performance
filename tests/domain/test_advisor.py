from dataclasses import replace

from llmperf.domain.advisor import (
    BALANCED_PLAN,
    HIGH_PERFORMANCE_PLAN,
    AdvisorInputs,
    advise,
    rated_ram_mhz,
)
from tests.domain.test_telemetry import make_sample

SAMPLE = make_sample(throttle=0x4)


def inputs(**overrides) -> AdvisorInputs:
    base = dict(
        sample=SAMPLE,
        power_plan=HIGH_PERFORMANCE_PLAN,
        ram_configured_mhz=6000,
        ram_rated_mhz=6000,
        competing_servers=[],
    )
    return AdvisorInputs(**{**base, **overrides})


def codes(items):
    return [item.code for item in items]


def test_healthy_machine_only_reports_power_cap_info():
    assert codes(advise(inputs())) == ["gpu.power_capped"]


def test_balanced_power_plan_offers_one_click_fix():
    advice = {a.code: a for a in advise(inputs(power_plan=BALANCED_PLAN))}["power.balanced_plan"]
    assert advice.severity == "warn"
    assert advice.action == "power_plan_high"


def test_ram_below_rated_speed_points_to_xmp():
    advice = {a.code: a for a in advise(inputs(ram_configured_mhz=4800))}["ram.below_rated"]
    assert advice.params == {"configured": 4800, "rated": 6000}
    assert advice.action is None


def test_low_vram_headroom():
    gpu = replace(SAMPLE.gpu, vram_used_mb=15600, vram_total_mb=16311)
    assert "vram.low_headroom" in codes(advise(inputs(sample=replace(SAMPLE, gpu=gpu))))


def test_swap_under_ram_pressure():
    host = replace(SAMPLE.host, ram_used_mb=31000, ram_total_mb=32452, swap_used_mb=4096)
    assert "ram.swapping" in codes(advise(inputs(sample=replace(SAMPLE, host=host))))


def test_huge_context_is_flagged_with_its_size():
    server = replace(SAMPLE.server, n_ctx=262144)
    advice = {a.code: a for a in advise(inputs(sample=replace(SAMPLE, server=server)))}
    assert advice["context.huge"].params == {"n_ctx": 262144}


def test_competing_model_servers_are_named():
    advice = {a.code: a for a in advise(inputs(competing_servers=["Ollama :11434 (qwen3:8b)"]))}
    assert advice["servers.competing"].params == {"servers": "Ollama :11434 (qwen3:8b)"}


def test_hot_gpu_warns():
    gpu = replace(SAMPLE.gpu, temp_c=78)
    assert "gpu.hot" in codes(advise(inputs(sample=replace(SAMPLE, gpu=gpu))))


def test_warnings_sorted_before_info():
    items = advise(inputs(power_plan=BALANCED_PLAN))
    assert [a.severity for a in items] == sorted(
        (a.severity for a in items), key=lambda s: s != "warn"
    )


def test_rated_speed_from_part_number():
    assert rated_ram_mhz("AX5U6000C3616G-DTLAB") == 6000
    assert rated_ram_mhz("CMK32GX5M2B5600C36") == 5600
    assert rated_ram_mhz("unknown") is None
