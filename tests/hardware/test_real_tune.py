"""تحقق حقيقي يدوي: الضبط التلقائي على Bonsai 27B بخمسة مرشحين (~4 دقائق).

uv run pytest -m hardware tests/hardware/test_real_tune.py -s
"""

import httpx
import pytest

from llmperf.adapters.bench_client import CompletionClient
from llmperf.adapters.env_probe import probe_environment
from llmperf.adapters.gguf_reader import read_gguf_metadata
from llmperf.adapters.llama_http import LlamaHttp
from llmperf.adapters.llama_process import JobProcessLauncher
from llmperf.adapters.nvml_gpu import NvmlGpu
from llmperf.adapters.process_scan import find_llama_servers, port_owner
from llmperf.domain.profile import parse_command, with_flag
from llmperf.services.bench_lab import BenchLab, BenchLabDeps, ServerInfo
from llmperf.services.fit_service import FitService
from llmperf.services.log_buffer import LogBuffer
from llmperf.services.server_supervisor import ServerSupervisor, SupervisorDeps
from llmperf.services.tuner import Tuner, TunerDeps
from tests.domain.test_profile import BONSAI_ARGV
from tests.hardware.test_real_bench_compare import MemorySink
from tests.hardware.test_real_server_lifecycle import NullProbe


class NoSave:
    def save_new_version(self, profile):
        raise AssertionError("hardware tuning test never saves profiles")


@pytest.mark.hardware
async def test_real_tuning_on_bonsai():
    gpu = NvmlGpu()
    assert gpu.read().util_pct < 10, "GPU must be idle"
    base = with_flag(parse_command(BONSAI_ARGV, "bonsai2-27b"), "--metrics", True)

    def totals():
        reading = gpu.read()
        return (reading.vram_total_mb, reading.vram_used_mb) if reading else None

    fits = FitService(read_gguf_metadata, totals)
    async with httpx.AsyncClient() as client:

        async def server_info(url):
            http = LlamaHttp(url, client)
            slots = await http.slots() or []
            props = await http.props() or {}
            return ServerInfo(
                True,
                slots[0].n_ctx if slots else None,
                sum(s.is_processing for s in slots),
                str(props.get("build_info")),
            )

        supervisor = ServerSupervisor(
            SupervisorDeps(
                launcher=JobProcessLauncher(),
                find_external=find_llama_servers,
                port_owner=port_owner,
                health=lambda url: LlamaHttp(url, client).health(),
                probe=NullProbe(),
                logs=LogBuffer(),
                fit_check=fits.check,
                sensor_ok=lambda: gpu.read() is not None,
                allow_without_sensor=lambda: False,
            )
        )
        lab = BenchLab(
            BenchLabDeps(
                client_factory=lambda url: CompletionClient(url, client),
                server_info=server_info,
                gpu=gpu,
                fingerprint=probe_environment,
                store=MemorySink(),
            )
        )
        tuner = Tuner(TunerDeps(supervisor, lab, fits.evaluate, gpu, NoSave()))
        report = await tuner.run(base, max_trials=5)

    print()
    for trial in report.trials:
        gen = f"{trial.gen_tps.median:.1f}" if trial.gen_tps else "-"
        prompt = f"{trial.prompt_tps.median:.0f}" if trial.prompt_tps else "-"
        ttft = f"{trial.ttft_ms.median:.0f}" if trial.ttft_ms else "-"
        print(
            f"{trial.name:10} {trial.status:15} est={trial.estimate_mb} vram={trial.vram_mb} "
            f"gen={gen} prompt={prompt} ttft={ttft}ms err={trial.error_code}"
        )
    print(f"recommended={report.recommended}")
    assert report.trials[0].status == "measured"
