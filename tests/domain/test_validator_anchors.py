"""أنماط التحقق تطابق النص كله: `$` في بايثون يقبل سطرًا جديدًا في النهاية، و\\Z لا يقبله.

أي قيمة تنتهي بسطر جديد كانت تمر إلى السجل أو المسارات أو أوامر النظام عبر المساعد المرفوع.
"""

import pytest

from llmperf.adapters.profile_store import _VALID_ID
from llmperf.adapters.session_meta import _NAME
from llmperf.domain.games import is_exe_name
from llmperf.domain.library import LibraryError, check_repo, is_model_file
from llmperf.domain.tweaks import BALANCED, TweakError, spec_of, validate
from llmperf.services.capture_service import FILE_NAME


@pytest.mark.parametrize("name", ["game.exe\n", "game.exe\r\n"])
def test_exe_name_rejects_trailing_newline(name):
    assert not is_exe_name(name)


def test_repo_id_rejects_trailing_newline():
    with pytest.raises(LibraryError):
        check_repo("org/model\n")


def test_model_file_rejects_trailing_newline():
    assert not is_model_file("model.gguf\n")


def test_power_plan_choice_rejects_trailing_newline():
    with pytest.raises(TweakError):
        validate(spec_of("power_plan"), "", "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635d\n")
    validate(spec_of("power_plan"), "", BALANCED)


def test_priority_target_rejects_trailing_newline():
    with pytest.raises(TweakError):
        validate(spec_of("process_priority"), "game.exe\n", "high")


def test_startup_target_rejects_newline_anywhere():
    with pytest.raises(TweakError):
        validate(spec_of("startup_app"), "user:App\nOther", True)
    with pytest.raises(TweakError):
        validate(spec_of("startup_app"), "user:App\n", True)


@pytest.mark.parametrize(
    ("pattern", "value"),
    [
        (_VALID_ID, "profile-1\n"),
        (_NAME, "20261029-101010_game.exe.csv\n"),
        (FILE_NAME, "20261029-101010_game.exe.csv\n"),
    ],
)
def test_file_name_patterns_reject_trailing_newline(pattern, value):
    assert not pattern.match(value)
    assert pattern.match(value.rstrip("\n"))
