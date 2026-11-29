"""اختبارات العتاد يدوية: تحتاج كرت NVIDIA وملفات نموذج Bonsai على هذا الجهاز.

على جهاز آخر (أو نسخة من المستودع بلا النموذج) تُتخطى برسالة واضحة بدل أن تفشل.
"""

from pathlib import Path

import pytest

from tests.domain.test_profile import BONSAI_ARGV

_NEEDS_MODEL = {
    "test_bonsai_vram_estimate.py",
    "test_real_bench_compare.py",
    "test_real_server_lifecycle.py",
    "test_real_tune.py",
}


@pytest.fixture(autouse=True)
def _require_local_model(request: pytest.FixtureRequest) -> None:
    if request.path.name not in _NEEDS_MODEL:
        return
    missing = [p for p in (BONSAI_ARGV[0], BONSAI_ARGV[2]) if not Path(p).is_file()]
    if missing:
        pytest.skip(f"local model files not found: {missing}")
