import pytest

from llmperf.adapters.nvml_gpu import NvmlGpu


@pytest.mark.hardware
def test_reads_real_gpu():
    reading = NvmlGpu().read()
    assert reading is not None
    assert "NVIDIA" in reading.name
    assert reading.vram_total_mb > 15000
