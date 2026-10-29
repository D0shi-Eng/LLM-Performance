from llmperf.domain.profile import parse_command
from llmperf.domain.tuning import Candidate, tuning_candidates
from llmperf.domain.vram import ModelGeometry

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


def test_short_kv_flags_already_q8_do_not_duplicate_baseline():
    # مراجعة M8: -ctk/-ctv المختصرة كانت تُهمل فيتكرر المرشح نفسه
    base = parse_command(
        ["s.exe", "-m", "m.gguf", "-c", "16384", "-ctk", "q8_0", "-ctv", "q8_0"], "x"
    )
    assert "kv-q8_0" not in names(tuning_candidates(base))


def test_short_kv_flags_are_replaced_not_duplicated():
    base = parse_command(["s.exe", "-m", "m.gguf", "-ctk", "q4_0", "-ctv", "q4_0"], "x")
    kv = {c.name: c for c in tuning_candidates(base)}["kv-q8_0"]
    assert (kv.profile.flags["-ctk"], kv.profile.flags["-ctv"]) == ("q8_0", "q8_0")
    assert "--cache-type-k" not in kv.profile.flags


MOE = ModelGeometry(
    n_layers=48, n_kv_heads=4, head_dim_k=128, head_dim_v=128, n_attention_layers=48, n_experts=128
)
DENSE = ModelGeometry(
    n_layers=64, n_kv_heads=8, head_dim_k=128, head_dim_v=128, n_attention_layers=64
)


def test_moe_with_experts_on_cpu_tries_moving_them_to_gpu():
    base = parse_command(["s.exe", "-m", "m.gguf", "-c", "16384", "--n-cpu-moe", "20"], "x")
    moe = {c.name: c for c in tuning_candidates(base, MOE)}
    assert moe["moe-cpu-10"].profile.flags["--n-cpu-moe"] == 10
    assert "--n-cpu-moe" not in moe["moe-cpu-0"].profile.flags


def test_no_moe_candidates_when_all_experts_already_on_gpu_or_model_is_dense():
    names_moe = names(tuning_candidates(BASE, MOE))
    names_dense = names(tuning_candidates(BASE, DENSE))
    assert not any(n.startswith("moe") for n in names_moe + names_dense)


def test_draft_model_candidate_keeps_draft_on_gpu():
    draft = {c.name: c for c in tuning_candidates(BASE, None, r"D:\m\draft-0.6b.gguf")}["draft"]
    flags = draft.profile.flags
    assert (flags["-md"], flags["-ngld"], flags["--draft-max"]) == (
        r"D:\m\draft-0.6b.gguf",
        999,
        16,
    )


def test_existing_draft_tries_other_draft_lengths():
    base = parse_command(["s.exe", "-m", "m.gguf", "-md", "d.gguf"], "x")
    assert [n for n in names(tuning_candidates(base)) if n.startswith("draft")] == [
        "draft-max-8",
        "draft-max-32",
    ]
