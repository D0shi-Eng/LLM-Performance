from llmperf.domain.bench import (
    DEFAULT_CASES,
    BenchCase,
    EnvFingerprint,
    Summary,
    cases_for,
    fingerprint_mismatches,
    summarize,
    verdict,
)

FP = EnvFingerprint(
    gpu_name="NVIDIA GeForce RTX 5060 Ti",
    driver="617.42",
    build="b10683-d8f26eec7",
    profile_hash="abc123def456",
    ram_mhz="4800",
    power_plan="381b4222",
)


def test_summary_of_five_values():
    summary = summarize([40.0, 42.0, 41.0, 45.0, 43.0])
    assert summary.median == 42.0
    assert summary.p10 == 40.4
    assert summary.p90 == 44.2


def test_summary_of_single_value_is_flat():
    assert summarize([7.0]) == Summary(7.0, 7.0, 7.0)


def test_overlapping_ranges_mean_no_difference():
    before = Summary(median=42.0, p10=40.0, p90=44.0)
    after = Summary(median=43.0, p10=41.0, p90=45.0)
    assert verdict(before, after, higher_is_better=True) == "no_difference"


def test_separated_ranges_show_improvement_or_regression():
    before = Summary(median=40.0, p10=39.0, p90=41.0)
    after = Summary(median=46.0, p10=45.0, p90=47.0)
    assert verdict(before, after, higher_is_better=True) == "improved"
    assert verdict(after, before, higher_is_better=True) == "regressed"


def test_lower_ttft_is_improvement():
    slow = Summary(median=900.0, p10=880.0, p90=920.0)
    fast = Summary(median=600.0, p10=590.0, p90=610.0)
    assert verdict(slow, fast, higher_is_better=False) == "improved"


def test_fingerprint_mismatch_ignores_varied_field():
    other_profile = EnvFingerprint(**{**FP.__dict__, "profile_hash": "zzz"})
    assert fingerprint_mismatches(FP, other_profile) == []


def test_fingerprint_mismatch_reports_environment_changes():
    new_driver = EnvFingerprint(**{**FP.__dict__, "driver": "620.01", "ram_mhz": "6000"})
    assert fingerprint_mismatches(FP, new_driver) == ["driver", "ram_mhz"]


def test_cases_beyond_context_are_excluded():
    kept, skipped = cases_for(16384, DEFAULT_CASES)
    assert kept == [BenchCase(512, 256), BenchCase(4096, 256)]
    assert skipped == [BenchCase(16384, 256)]
