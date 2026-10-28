"""خادم وهمي لوضع LLMPERF_FAKE=1: تشغيل وإيقاف دون عمليات حقيقية ولا كرت شاشة."""

from __future__ import annotations

import itertools
from collections.abc import Callable, Sequence
from pathlib import Path

from llmperf.adapters.discovery import DiscoveredServer, ListeningPort
from llmperf.domain.bench import IterationMetrics
from llmperf.domain.profile import parse_command
from llmperf.domain.telemetry import ServerStatus
from llmperf.services.advisor_service import MachineFacts
from llmperf.services.bench_lab import ServerInfo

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


class FakeBenchClient:
    """أرقام قياس ثابتة قريبة من Bonsai الحقيقي (~45 توكن/ث) للاختبارات."""

    def __init__(self) -> None:
        self._calls = 0

    async def token_ids(self, count: int) -> list[int]:
        return [1] * count

    async def run(self, prompt_ids: list[int], n_predict: int) -> IterationMetrics:
        self._calls += 1
        jitter = (self._calls % 3) * 0.2
        return IterationMetrics(
            ttft_ms=len(prompt_ids) / 5.0 + jitter,
            prompt_tps=5000.0 - jitter,
            gen_tps=45.0 + jitter,
        )


async def fake_server_info(url: str) -> ServerInfo:
    return ServerInfo(ready=True, n_ctx=16384, busy=0, build="b10683-d8f26eec7")


FAKE_LISTENERS = [
    ListeningPort(8080, 11200, "llama-server.exe"),
    ListeningPort(11434, 33120, "ollama.exe"),
    ListeningPort(1234, 4410, "LM Studio.exe"),
]

_FAKE_FOUND = {
    8080: DiscoveredServer(
        "http://127.0.0.1:8080",
        8080,
        "llama.cpp",
        "llama-server.exe",
        11200,
        ["bonsai-2-27b"],
        [],
        "b10683-d8f26eec7",
    ),
    11434: DiscoveredServer(
        "http://127.0.0.1:11434",
        11434,
        "ollama",
        "ollama.exe",
        33120,
        ["qwen3:8b", "llama3.2:3b"],
        ["qwen3:8b"],
        None,
    ),
    1234: DiscoveredServer(
        "http://127.0.0.1:1234",
        1234,
        "lm-studio",
        "LM Studio.exe",
        4410,
        ["google/gemma-3-12b"],
        [],
        None,
    ),
}


async def fake_probe_port(port: int, process: str, pid: int) -> DiscoveredServer | None:
    return _FAKE_FOUND.get(port)


_FAKE_PLAN = ["381b4222-f694-41f0-9685-ff5bb260df2e"]


def fake_machine_facts() -> MachineFacts:
    return MachineFacts(_FAKE_PLAN[0], 4800, "AX5U6000C3616G-DTLAB")


def fake_set_power_plan(guid: str) -> bool:
    _FAKE_PLAN[0] = guid
    return True
