from pathlib import Path

import pytest

from llmperf.adapters.gguf_reader import read_gguf_metadata
from llmperf.domain.vram import estimate_vram, geometry_from_metadata

BONSAI = Path(r"D:\Bonsi\Bonsai-demo\models\bonsai2-gguf\27B\Ternary-Bonsai-2-27B-PQ2_0.gguf")
MEASURED_MB = 7400  # nvidia-smi أثناء تشغيل Bonsai بـ -c 16384 و KV q4_0 (2026-10-28)


@pytest.mark.hardware
def test_bonsai_estimate_close_to_measured():
    geometry = geometry_from_metadata(read_gguf_metadata(BONSAI))
    estimate = estimate_vram(geometry, BONSAI.stat().st_size, 0, 16384, "q4_0", "q4_0", False)
    print(geometry, estimate)
    # التقدير يجب أن يكون محافظًا (لا يقل عن المقاس بأكثر من 5%) ولا يبالغ بأكثر من 25%
    assert MEASURED_MB * 0.95 <= estimate.total_mb <= MEASURED_MB * 1.25
