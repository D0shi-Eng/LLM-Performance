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
