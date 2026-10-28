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


LONG_CASE = BenchCase(4096, 256)


def _run(fp, gen_values, case=LONG_CASE, status="completed"):
    from llmperf.domain.bench import BenchRun, CaseResult, IterationMetrics

    iterations = [IterationMetrics(800.0, 5000.0, value) for value in gen_values]
    return BenchRun(
        id=1,
        created_at=0.0,
        label="x",
        target_url="u",
        profile_id="p",
        profile_version=1,
        fingerprint=fp,
        cases=[CaseResult.from_iterations(case, iterations)],
        skipped=[],
        temp_start_c=40,
        temp_end_c=60,
        throttle_seen=[],
        status=status,
    )


def test_compare_runs_gives_verdict_per_metric():
    from llmperf.domain.bench import compare_runs

    before = _run(FP, [40.0, 40.5, 41.0, 40.2, 40.8])
    after = _run(
        EnvFingerprint(**{**FP.__dict__, "profile_hash": "new"}), [46.0, 46.5, 47.0, 46.2, 46.8]
    )
    comparison = compare_runs(before, after)
    assert comparison.mismatches == []
    assert comparison.cases[0].gen_tps == "improved"
    assert comparison.cases[0].ttft_ms == "no_difference"
    assert comparison.valid is True


def test_compare_flags_environment_mismatch_as_invalid():
    from llmperf.domain.bench import compare_runs

    other = EnvFingerprint(**{**FP.__dict__, "ram_mhz": "6000"})
    comparison = compare_runs(_run(FP, [40.0]), _run(other, [48.0]))
    assert comparison.mismatches == ["ram_mhz"]
    assert comparison.valid is False


def test_compare_only_matches_common_cases():
    from llmperf.domain.bench import compare_runs

    a = _run(FP, [40.0], case=BenchCase(512, 256))
    b = _run(FP, [41.0], case=BenchCase(4096, 256))
    assert compare_runs(a, b).cases == []


def test_compare_with_incomplete_run_is_invalid():
    from llmperf.domain.bench import compare_runs

    assert compare_runs(_run(FP, [40.0]), _run(FP, [41.0], status="cancelled")).valid is False


def test_tiny_separated_difference_is_not_meaningful():
    # قياس حقيقي على Bonsai: 44.6 مقابل 45.0 توكن/ث، مدى ضيق جدًا لا يتداخل
    q4 = Summary(median=44.6, p10=44.5, p90=44.8)
    q8 = Summary(median=45.0, p10=45.0, p90=45.1)
    assert verdict(q4, q8, higher_is_better=True) == "no_difference"


def test_separated_difference_above_two_percent_counts():
    before = Summary(median=44.6, p10=44.5, p90=44.8)
    after = Summary(median=46.0, p10=45.9, p90=46.1)
    assert verdict(before, after, higher_is_better=True) == "improved"
