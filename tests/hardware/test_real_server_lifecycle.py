"""تحقق حقيقي يدوي: تشغيل Bonsai 27B من الأداة ثم إيقافه، والتأكد من عدم بقاء عملية يتيمة.

يُشغَّل فقط والكرت خامل ولا يعمل أي خادم llama آخر:
    uv run pytest -m hardware tests/hardware/test_real_server_lifecycle.py -s
"""

import asyncio
import time

import httpx
import psutil
import pytest

from llmperf.adapters.gguf_reader import read_gguf_metadata
from llmperf.adapters.llama_http import LlamaHttp
from llmperf.adapters.llama_process import JobProcessLauncher
from llmperf.adapters.nvml_gpu import NvmlGpu
from llmperf.adapters.process_scan import find_llama_servers, port_owner
from llmperf.domain.profile import parse_command, with_flag
from llmperf.domain.telemetry import Ownership
from llmperf.services.fit_service import FitService
from llmperf.services.log_buffer import LogBuffer
from llmperf.services.server_supervisor import ServerSupervisor, SupervisorDeps, SupervisorState
from tests.domain.test_profile import BONSAI_ARGV


class NullProbe:
    def target(self, url: str, ownership: Ownership) -> None:
        pass

    def reset(self) -> None:
        pass


@pytest.mark.hardware
async def test_start_and_stop_bonsai_through_supervisor():
    gpu = NvmlGpu()
    baseline = gpu.read()
    assert baseline is not None and baseline.util_pct < 10, "GPU must be idle"
    profile = with_flag(parse_command(BONSAI_ARGV, "bonsai2-27b"), "--metrics", True)

    def totals():
        reading = gpu.read()
        return (reading.vram_total_mb, reading.vram_used_mb) if reading else None

    fits = FitService(read_gguf_metadata, totals)
    estimate = fits.evaluate(profile).estimate
    logs = LogBuffer()
    async with httpx.AsyncClient() as client:
        supervisor = ServerSupervisor(
            SupervisorDeps(
                launcher=JobProcessLauncher(),
                find_external=lambda exclude: find_llama_servers(exclude),
                port_owner=port_owner,
                health=lambda url: LlamaHttp(url, client).health(),
                probe=NullProbe(),
                logs=logs,
                fit_check=fits.check,
                sensor_ok=lambda: gpu.read() is not None,
                allow_without_sensor=lambda: False,
            )
        )
        started = time.monotonic()
        snapshot = await supervisor.start(profile)
        load_s = time.monotonic() - started
        assert snapshot.state == SupervisorState.READY, (snapshot, logs.tail(30))
        await asyncio.sleep(2)
        loaded = gpu.read()
        pid = snapshot.pid
        await supervisor.stop()

    await asyncio.sleep(3)
    after = gpu.read()
    print(
        f"\nload={load_s:.1f}s estimate={estimate.total_mb}MB "
        f"measured_delta={loaded.vram_used_mb - baseline.vram_used_mb}MB "
        f"vram_after_stop={after.vram_used_mb}MB pid_alive={psutil.pid_exists(pid)}"
    )
    assert not psutil.pid_exists(pid)
    assert after.vram_used_mb - baseline.vram_used_mb < 200
