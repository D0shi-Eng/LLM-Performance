import pytest

from llmperf.domain.games import is_exe_name, running_game, vram_action


def test_running_game_is_case_insensitive_and_follows_list_order():
    names = ["explorer.exe", "CS2.exe", "steam.exe"]
    assert running_game(names, ["eldenring.exe", "cs2.exe"]) == "cs2.exe"
    assert running_game(names, ["eldenring.exe"]) is None


@pytest.mark.parametrize(
    ("game", "freed", "model", "action"),
    [
        ("cs2.exe", False, True, "free"),
        ("cs2.exe", True, False, None),
        (None, True, False, "restore"),
        (None, False, True, None),
        ("cs2.exe", False, False, None),
    ],
)
def test_vram_action(game, freed, model, action):
    assert vram_action(game, freed, model) == action


@pytest.mark.parametrize("name", ["cs2.exe", "Game-Win64-Shipping.exe"])
def test_valid_exe_names(name):
    assert is_exe_name(name)


@pytest.mark.parametrize("name", ["", "game", "..\\x.exe", "a b.exe", 5])
def test_invalid_exe_names(name):
    assert not is_exe_name(name)
