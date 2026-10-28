import json

from llmperf.domain.telemetry import (
    GpuReading,
    HostReading,
    Ownership,
    ServerReading,
    ServerStatus,
    TelemetrySample,
    ThrottleReason,
    decode_throttle_reasons,
    primary_bottleneck,
    sample_to_dict,
)

_UNSET = object()


def make_sample(throttle: int = 0, gpu=_UNSET) -> TelemetrySample:
    if gpu is _UNSET:
        gpu = GpuReading(
            name="NVIDIA GeForce RTX 5060 Ti",
            util_pct=96,
            vram_used_mb=7400,
            vram_total_mb=16311,
            temp_c=62,
            power_w=156.24,
            power_limit_w=180.0,
            clock_gr_mhz=2790,
            clock_mem_mhz=13801,
            fan_pct=57,
            throttle=decode_throttle_reasons(throttle),
        )
    host = HostReading(
        cpu_pct=12.5,
        cpu_per_core=(10.0, 15.0),
        ram_used_mb=30000,
        ram_total_mb=32452,
        swap_used_mb=515,
    )
    server = ServerReading(
        status=ServerStatus.READY,
        ownership=Ownership.EXTERNAL,
        base_url="http://127.0.0.1:8080",
        build="b10683-d8f26eec7",
        model_alias="bonsai-2-27b",
        n_ctx=16384,
        slots_busy=1,
        gen_tok_s=40.0,
        prompt_tok_s_avg=None,
        n_tokens_max=None,
        metrics_enabled=False,
    )
    return TelemetrySample(t=1.0, gpu=gpu, host=host, server=server)


def test_decode_power_cap_and_idle():
    assert decode_throttle_reasons(0x5) == {ThrottleReason.GPU_IDLE, ThrottleReason.SW_POWER_CAP}


def test_decode_ignores_unknown_bits():
    assert decode_throttle_reasons(0x100) == frozenset()


def test_thermal_beats_power_cap():
    reasons = frozenset({ThrottleReason.SW_POWER_CAP, ThrottleReason.HW_THERMAL})
    assert primary_bottleneck(reasons) == ThrottleReason.HW_THERMAL


def test_idle_only_is_not_a_bottleneck():
    assert primary_bottleneck(frozenset({ThrottleReason.GPU_IDLE})) is None


def test_sample_to_dict_is_json_ready():
    d = sample_to_dict(make_sample(throttle=0x4))
    json.dumps(d)
    assert d["gpu"]["throttle"] == ["sw_power_cap"]
    assert d["gpu"]["bottleneck"] == "sw_power_cap"
    assert d["server"]["status"] == "ready"
    assert d["host"]["cpu_per_core"] == [10.0, 15.0]


def test_sample_to_dict_without_gpu():
    assert sample_to_dict(make_sample(gpu=None))["gpu"] is None
