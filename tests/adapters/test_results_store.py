import sqlite3

import pytest

from llmperf.adapters import results_store
from llmperf.adapters.results_store import ResultsStore
from llmperf.domain.bench import BenchCase, BenchRun, CaseResult, EnvFingerprint, IterationMetrics

FP = EnvFingerprint("RTX", "617.42", "b10683", "abc", "4800", "381b")


def make_run(label="q4") -> BenchRun:
    iterations = [IterationMetrics(800.0, 5000.0, 45.0), IterationMetrics(810.0, 4990.0, 44.5)]
    return BenchRun(
        id=None,
        created_at=1793150000.0,
        label=label,
        target_url="http://127.0.0.1:8090",
        profile_id="bonsai2-27b",
        profile_version=1,
        fingerprint=FP,
        cases=[CaseResult.from_iterations(BenchCase(4096, 256), iterations)],
        skipped=[BenchCase(16384, 256)],
        temp_start_c=34,
        temp_end_c=58,
        throttle_seen=["sw_power_cap"],
        status="completed",
    )


def test_roundtrip_preserves_everything(tmp_path):
    store = ResultsStore(tmp_path / "results.db")
    run_id = store.save(make_run())
    loaded = store.get(run_id)
    assert loaded.id == run_id
    assert loaded.fingerprint == FP
    assert loaded.cases[0].gen_tps.median == 44.75
    assert loaded.skipped == [BenchCase(16384, 256)]
    assert loaded.throttle_seen == ["sw_power_cap"]


def test_list_returns_newest_first(tmp_path):
    store = ResultsStore(tmp_path / "results.db")
    first = store.save(make_run("a"))
    second = store.save(make_run("b"))
    assert [run.id for run in store.list()] == [second, first]


def test_get_unknown_returns_none(tmp_path):
    assert ResultsStore(tmp_path / "results.db").get(999) is None


def test_every_connection_is_closed(tmp_path, monkeypatch):
    # مراجعة M4: الاتصالات كانت تُترك مفتوحة حتى يجمعها المنظّف (تحذيرات ResourceWarning)
    opened: list[sqlite3.Connection] = []
    real_connect = sqlite3.connect

    def tracking(*args, **kwargs):
        connection = real_connect(*args, **kwargs)
        opened.append(connection)
        return connection

    monkeypatch.setattr(results_store.sqlite3, "connect", tracking)
    store = ResultsStore(tmp_path / "results.db")
    run_id = store.save(make_run())
    store.list()
    store.get(run_id)
    assert len(opened) == 4
    for connection in opened:
        with pytest.raises(sqlite3.ProgrammingError):
            connection.execute("SELECT 1")
