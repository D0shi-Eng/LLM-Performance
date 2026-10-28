from llmperf.domain.profile import parse_command
from llmperf.domain.tuning import Candidate, tuning_candidates

BASE = parse_command(
    ["s.exe", "-m", "m.gguf", "-c", "16384", "--cache-type-k", "q4_0", "--cache-type-v", "q4_0"],
    "bonsai2-27b",
)


def names(candidates: list[Candidate]) -> list[str]:
    return [c.name for c in candidates]


def test_baseline_comes_first_unchanged():
    first = tuning_candidates(BASE)[0]
    assert first.name == "baseline"
    assert first.profile.flags == BASE.flags


def test_batch_sizes_then_kv_then_context():
    assert names(tuning_candidates(BASE)) == [
        "baseline",
        "ub-1024",
        "ub-2048",
        "kv-q8_0",
        "ctx-32768",
    ]


def test_ubatch_candidates_raise_batch_to_match():
    ub = {c.name: c for c in tuning_candidates(BASE)}["ub-2048"]
    assert ub.profile.flags["-ub"] == 2048
    assert ub.profile.flags["-b"] == 2048


def test_kv_candidate_changes_both_cache_types():
    kv = {c.name: c for c in tuning_candidates(BASE)}["kv-q8_0"]
    assert (kv.profile.flags["--cache-type-k"], kv.profile.flags["--cache-type-v"]) == (
        "q8_0",
        "q8_0",
    )


def test_variants_already_in_base_are_not_repeated():
    base = parse_command(
        [
            "s.exe",
            "-m",
            "m.gguf",
            "-c",
            "32768",
            "-ub",
            "1024",
            "-b",
            "1024",
            "--cache-type-k",
            "q8_0",
            "--cache-type-v",
            "q8_0",
        ],
        "x",
    )
    assert names(tuning_candidates(base)) == ["baseline", "ub-2048", "ctx-65536"]


def test_candidates_never_save_versions():
    assert all(c.profile.version == BASE.version for c in tuning_candidates(BASE))
