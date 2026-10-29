import pytest

from llmperf.domain.changes import Change, latest_active, reapply_targets, revert_order, revertable
from llmperf.domain.tweaks import TweakError


def change(id, tweak="game_mode", target="", before=False, after=True, status="applied"):
    return Change(id, tweak, target, before, after, at=float(id), status=status)


def code_of(fn):
    with pytest.raises(TweakError) as info:
        fn()
    return info.value.code


def test_unknown_change_is_reported():
    assert code_of(lambda: revertable([], 7)) == "change.not_found"


def test_reverted_change_cannot_be_reverted_again():
    history = [change(1, status="reverted")]
    assert code_of(lambda: revertable(history, 1)) == "change.already_reverted"


def test_failed_change_has_nothing_to_revert():
    assert code_of(lambda: revertable([change(1, status="failed")], 1)) == "change.not_applied"


def test_older_change_on_same_setting_must_wait_for_newer():
    # التراجع عن الأقدم أولًا سيدهس التغيير الأحدث على نفس الإعداد
    history = [change(1), change(2, before=True, after=False)]
    assert code_of(lambda: revertable(history, 1)) == "change.superseded"
    assert revertable(history, 2).id == 2


def test_changes_on_different_targets_are_independent():
    history = [change(1, "startup_app", "user:A"), change(2, "startup_app", "user:B")]
    assert revertable(history, 1).id == 1


def test_revert_all_goes_newest_first_and_skips_inactive():
    history = [change(1), change(2, "hags"), change(3, status="failed"), change(4, "hags")]
    assert [c.id for c in revert_order(history)] == [4, 2, 1]


def test_latest_active_per_setting():
    history = [change(1), change(2, before=True, after=False), change(3, "hags", status="reverted")]
    assert [c.id for c in latest_active(history)] == [2]


def test_power_limit_is_reapplied_because_it_resets_on_reboot():
    history = [
        change(1, "gpu_power_limit", before=180, after=150),
        change(2, "gpu_power_limit", before=150, after=140),
        change(3, "game_mode"),
    ]
    assert [(c.tweak, c.after) for c in reapply_targets(history)] == [("gpu_power_limit", 140)]
