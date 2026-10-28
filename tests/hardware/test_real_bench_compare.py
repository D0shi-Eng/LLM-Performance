"""تحقق حقيقي يدوي: قياس Bonsai 27B بذاكرة KV q4_0 ثم q8_0 ومقارنتهما بحكم المختبر.

يُشغَّل فقط والكرت خامل ولا يعمل أي خادم llama آخر (~4 دقائق):
    uv run pytest -m hardware tests/hardware/test_real_bench_compare.py -s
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
from llmperf.domain.bench import BenchCase, compare_runs
from llmperf.domain.profile import parse_command, profile_hash, with_flag
from llmperf.services.bench_lab import BenchLab, BenchLabDeps, BenchRequest, ServerInfo
from llmperf.services.fit_service import FitService
from llmperf.services.log_buffer import LogBuffer
from llmperf.services.server_supervisor import ServerSupervisor, SupervisorDeps, SupervisorState
from tests.domain.test_profile import BONSAI_ARGV
from tests.hardware.test_real_server_lifecycle import NullProbe

CASES = (BenchCase(512, 128), BenchCase(4096, 128))


class MemorySink:
    def __init__(self):
        self.count = 0

    def save(self, run):
        self.count += 1
        return self.count


@pytest.mark.hardware
async def test_q4_vs_q8_kv_cache_on_bonsai():
    gpu = NvmlGpu()
    assert gpu.read().util_pct < 10, "GPU must be idle"
    base = with_flag(parse_command(BONSAI_ARGV, "bonsai2-27b"), "--metrics", True)
    variants = {
        "kv-q4_0": base,
        "kv-q8_0": with_flag(with_flag(base, "--cache-type-k", "q8_0"), "--cache-type-v", "q8_0"),
    }

    def totals():
        reading = gpu.read()
        return (reading.vram_total_mb, reading.vram_used_mb) if reading else None

    fits = FitService(read_gguf_metadata, totals)
    runs = {}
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
        for label, profile in variants.items():
            snapshot = await supervisor.start(profile)
            assert snapshot.state == SupervisorState.READY
            loaded_vram = gpu.read().vram_used_mb
            try:
                runs[label] = await lab.run(
                    BenchRequest(
                        target_url=profile.base_url,
                        label=label,
                        profile_id=profile.id,
                        profile_version=1,
                        profile_hash=profile_hash(profile),
                        cases=CASES,
                        repeats=3,
                    )
                )
            finally:
                await supervisor.stop()
            print(
                f"\n{label}: vram={loaded_vram}MB status={runs[label].status} "
                f"temp {runs[label].temp_start_c}->{runs[label].temp_end_c} "
                f"throttle={runs[label].throttle_seen}"
            )
            for case in runs[label].cases:
                gen = case.gen_tps
                print(
                    f"  {case.case.prompt_tokens}->{case.case.gen_tokens}: "
                    f"gen {gen.median:.1f} [{gen.p10:.1f}-{gen.p90:.1f}] "
                    f"prompt {case.prompt_tps.median:.0f} ttft {case.ttft_ms.median:.0f}ms"
                )

    comparison = compare_runs(runs["kv-q4_0"], runs["kv-q8_0"])
    print(f"mismatches={comparison.mismatches} valid={comparison.valid}")
    for item in comparison.cases:
        print(
            f"  {item.case.prompt_tokens}: gen={item.gen_tps} prompt={item.prompt_tps} "
            f"ttft={item.ttft_ms}"
        )
    assert comparison.valid
