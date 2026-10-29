import pytest

from llmperf.adapters.settings_store import Settings, SettingsStore


def test_settings_defaults_when_missing(tmp_path):
    assert SettingsStore(tmp_path / "settings.json").load() == Settings(lang="ar", digits="latn")


def test_settings_corrupt_file_gives_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{not json", encoding="utf-8")
    assert SettingsStore(path).load() == Settings()


def test_settings_invalid_values_give_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"lang": "fr", "digits": "roman"}', encoding="utf-8")
    assert SettingsStore(path).load() == Settings()


def test_settings_roundtrip(tmp_path):
    store = SettingsStore(tmp_path / "nested" / "settings.json")
    store.save(Settings(lang="en", digits="arab"))
    assert store.load() == Settings(lang="en", digits="arab")


def test_thermal_defaults(tmp_path):
    settings = SettingsStore(tmp_path / "s.json").load()
    assert (settings.warn_temp_c, settings.stop_temp_c, settings.allow_without_sensor) == (
        75,
        80,
        False,
    )


def test_stop_threshold_above_85_rejected():
    import pytest

    with pytest.raises(ValueError):
        Settings.from_mapping({"stop_temp_c": 90})


def test_warn_must_be_below_stop():
    import pytest

    with pytest.raises(ValueError):
        Settings.from_mapping({"warn_temp_c": 80, "stop_temp_c": 80})


def test_theme_defaults_to_system_and_validates():
    import pytest

    assert Settings().theme == "system"
    assert Settings.from_mapping({"theme": "dark"}).theme == "dark"
    with pytest.raises(ValueError):
        Settings.from_mapping({"theme": "neon"})


def test_games_round_trip_as_list_in_json(tmp_path):
    store = SettingsStore(tmp_path / "s.json")
    store.save(Settings.from_mapping({"games": ["cs2.exe"], "free_vram_for_games": True}))
    loaded = store.load()
    assert (loaded.games, loaded.free_vram_for_games) == (("cs2.exe",), True)


@pytest.mark.parametrize(
    "games",
    [["cs2"], ["a.exe", "A.EXE"], ["..\\x.exe"], [f"g{i}.exe" for i in range(51)], "cs2.exe"],
)
def test_invalid_game_lists_are_rejected(games):
    with pytest.raises(ValueError):
        Settings.from_mapping({"games": games})
