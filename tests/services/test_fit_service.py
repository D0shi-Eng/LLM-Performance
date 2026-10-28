from pathlib import Path

from llmperf.domain.profile import parse_command
from llmperf.services.fit_service import FitService
from tests.domain.test_vram import HYBRID_META

MB = 2**20


def make_service(tmp_path, totals=(16311, 300)):
    model = tmp_path / "m.gguf"
    model.write_bytes(b"x" * (10 * MB))
    mmproj = tmp_path / "p.gguf"
    mmproj.write_bytes(b"x" * (2 * MB))
    service = FitService(read_metadata=lambda path: HYBRID_META, gpu_totals=lambda: totals)
    return service, model, mmproj


def test_reads_context_and_kv_types_from_flags(tmp_path):
    service, model, _ = make_service(tmp_path)
    profile = parse_command(
        [
            "s.exe",
            "-m",
            str(model),
            "-c",
            "16384",
            "--cache-type-k",
            "q4_0",
            "--cache-type-v",
            "q4_0",
        ],
        "x",
    )
    fit = service.evaluate(profile)
    assert fit.estimate.kv_mb == 288
    assert fit.free_mb == 16311 - 300 - 1024
    assert fit.fits is True


def test_short_flag_aliases_and_defaults(tmp_path):
    service, model, _ = make_service(tmp_path)
    short = service.evaluate(
        parse_command(
            ["s.exe", "-m", str(model), "--ctx-size", "16384", "-ctk", "q8_0", "-ctv", "q8_0"], "x"
        )
    )
    default = service.evaluate(parse_command(["s.exe", "-m", str(model)], "x"))
    assert short.estimate.kv_mb == 544
    assert default.estimate.kv_mb > 0  # السياق الافتراضي 4096 بـ f16


def test_mmproj_counted_only_when_offloaded(tmp_path):
    service, model, mmproj = make_service(tmp_path)
    base = ["s.exe", "-m", str(model), "--mmproj", str(mmproj)]
    on_gpu = service.evaluate(parse_command(base, "x"))
    on_cpu = service.evaluate(parse_command([*base, "--no-mmproj-offload"], "x"))
    assert (on_gpu.estimate.mmproj_mb, on_cpu.estimate.mmproj_mb) == (2, 0)


def test_insufficient_memory_reported(tmp_path):
    service, model, _ = make_service(tmp_path, totals=(2048, 1500))
    result = service.check(parse_command(["s.exe", "-m", str(model), "-c", "65536"], "x"))
    assert result.fits is False
    assert result.free_mb == 0
    assert result.need_mb > 0


def test_unknown_gpu_does_not_block(tmp_path):
    service, model, _ = make_service(tmp_path, totals=None)
    fit = service.evaluate(parse_command(["s.exe", "-m", str(model)], "x"))
    assert (fit.fits, fit.free_mb) == (None, None)
    assert service.check(parse_command(["s.exe", "-m", str(model)], "x")).fits is True


def test_metadata_is_cached_per_file(tmp_path):
    calls = []
    model = tmp_path / "m.gguf"
    model.write_bytes(b"x")
    service = FitService(
        read_metadata=lambda p: calls.append(p) or HYBRID_META, gpu_totals=lambda: (16311, 0)
    )
    profile = parse_command(["s.exe", "-m", str(model)], "x")
    service.evaluate(profile)
    service.evaluate(profile)
    assert calls == [Path(model)]
