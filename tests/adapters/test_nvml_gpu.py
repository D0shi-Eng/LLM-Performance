import logging

from llmperf.adapters.nvml_gpu import NvmlGpu
from llmperf.domain.telemetry import ThrottleReason
from tests.adapters.fake_nvml import FakeNvml


def test_read_maps_fields():
    reading = NvmlGpu(nvml=FakeNvml()).read()
    assert reading is not None
    assert reading.vram_used_mb == 7400
    assert reading.vram_total_mb == 16311
    assert reading.power_w == 156.24
    assert reading.power_limit_w == 180.0
    assert reading.clock_gr_mhz == 2790 and reading.clock_mem_mhz == 13801
    assert reading.throttle == {ThrottleReason.SW_POWER_CAP}


def test_read_returns_none_when_init_fails():
    nvml = FakeNvml()
    nvml.fail_next_init = 1
    assert NvmlGpu(nvml=nvml).read() is None


def test_read_recovers_after_failure():
    nvml = FakeNvml()
    gpu = NvmlGpu(nvml=nvml)
    nvml.fail_reads = 1
    assert gpu.read() is None
    assert gpu.read() is not None
    assert nvml.init_calls == 2


def test_fan_not_supported_gives_none():
    assert NvmlGpu(nvml=FakeNvml(fan=None)).read().fan_pct is None


def test_falls_back_to_legacy_throttle_api():
    reading = NvmlGpu(nvml=FakeNvml(reasons=0x40, legacy_only=True)).read()
    assert reading.throttle == {ThrottleReason.HW_THERMAL}


def test_vram_excludes_driver_reserved_memory_like_nvidia_smi():
    assert NvmlGpu(nvml=FakeNvml()).read().vram_used_mb == 7400


def test_vram_falls_back_to_v1_when_v2_missing():
    nvml = FakeNvml()
    del FakeNvml.nvmlMemory_v2
    try:
        assert NvmlGpu(nvml=nvml).read().vram_used_mb == 7661
    finally:
        FakeNvml.nvmlMemory_v2 = 0x02000028


def test_unavailable_warning_logged_once_until_recovery(caplog):
    # مراجعة M7: كل عينة (مرة في الثانية) كانت تكتب تحذيرًا فيمتلئ السجل
    nvml = FakeNvml()
    nvml.fail_next_init = 3
    gpu = NvmlGpu(nvml)
    with caplog.at_level(logging.INFO, logger="llmperf.adapters.nvml_gpu"):
        for _ in range(3):
            assert gpu.read() is None
        assert gpu.read() is not None
        nvml.fail_reads = 1
        assert gpu.read() is None
    messages = [record.getMessage() for record in caplog.records]
    assert [m.startswith("NVML unavailable") for m in messages].count(True) == 2
    assert any(m.startswith("NVML recovered") for m in messages)
