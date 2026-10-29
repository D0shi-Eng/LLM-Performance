from llmperf.adapters.journal_store import JournalStore


def make(tmp_path):
    clock = iter(range(100, 200))
    return JournalStore(tmp_path / "changes.jsonl", now=lambda: float(next(clock)))


def test_changes_get_increasing_ids_and_persist(tmp_path):
    store = make(tmp_path)
    store.append("game_mode", "", None, True, "applied")
    store.append("hags", "", False, True, "failed", error="tweak.write_failed")
    reloaded = JournalStore(tmp_path / "changes.jsonl")
    assert [(c.id, c.tweak, c.status, c.error) for c in reloaded.all()] == [
        (1, "game_mode", "applied", None),
        (2, "hags", "failed", "tweak.write_failed"),
    ]


def test_revert_is_an_event_not_a_rewrite(tmp_path):
    store = make(tmp_path)
    store.append("game_mode", "", None, True, "applied")
    store.mark_reverted(1)
    lines = (tmp_path / "changes.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    change = store.all()[0]
    assert (change.status, change.reverted_at) == ("reverted", 101.0)


def test_truncated_last_line_does_not_break_history(tmp_path):
    store = make(tmp_path)
    store.append("game_mode", "", None, True, "applied")
    with (tmp_path / "changes.jsonl").open("a", encoding="utf-8") as handle:
        handle.write('{"change": {"id": 2, "tw')
    assert [c.id for c in store.all()] == [1]
    assert store.append("hags", "", None, True, "applied").id == 2
