"""خادم وهمي لوضع LLMPERF_FAKE=1: تشغيل وإيقاف دون عمليات حقيقية ولا كرت شاشة."""

from __future__ import annotations

import itertools
from collections.abc import Callable, Sequence
from pathlib import Path

from llmperf.domain.profile import parse_command
from llmperf.domain.telemetry import ServerStatus

FAKE_METADATA: dict[str, object] = {
    "general.architecture": "qwen35",
    "qwen35.block_count": 64,
    "qwen35.attention.head_count": 24,
    "qwen35.attention.head_count_kv": 4,
    "qwen35.attention.key_length": 256,
    "qwen35.attention.value_length": 256,
    "qwen35.full_attention_interval": 4,
}

_pids = itertools.count(50_000)


class FakeManagedProcess:
    def __init__(self) -> None:
        self.pid = next(_pids)
        self._exit: int | None = None

    def poll(self) -> int | None:
        return self._exit

    def terminate_and_wait(self, timeout_s: float) -> int | None:
        self._exit = 0
        return 0


class FakeLauncher:
    def launch(self, argv: Sequence[str], log_sink: Callable[[str], None]) -> FakeManagedProcess:
        log_sink(f"[fake] launching: {' '.join(argv)}")
        log_sink("[fake] model loaded, server is listening")
        return FakeManagedProcess()


async def fake_health(url: str) -> ServerStatus:
    return ServerStatus.READY


def seed_fake_profile(store_root: Path, save: Callable[..., object]) -> None:
    """ملف إعدادات وهمي واحد بنموذج صغير حتى تظهر صفحة النماذج في الاختبارات."""
    model = store_root / "fake-bonsai-27b.gguf"
    model.parent.mkdir(parents=True, exist_ok=True)
    model.write_bytes(b"GGUF" + b"\0" * 4096)
    argv = [
        "llama-server.exe",
        "-m",
        str(model),
        "--port",
        "8090",
        "-ngl",
        "99",
        "-c",
        "16384",
        "--cache-type-k",
        "q4_0",
        "--cache-type-v",
        "q4_0",
        "--metrics",
    ]
    save(parse_command(argv, "bonsai2-27b"))
