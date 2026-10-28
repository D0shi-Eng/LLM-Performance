import pytest

from llmperf.adapters.profile_store import ProfileError, ProfileStore
from llmperf.domain.profile import parse_command, with_flag


@pytest.fixture
def model(tmp_path):
    path = tmp_path / "m.gguf"
    path.write_bytes(b"GGUF")
    return path


def make_profile(model, profile_id="bonsai2-27b"):
    return parse_command(
        ["llama-server.exe", "-m", str(model), "-c", "16384", "--alias", "bonsai"], profile_id
    )


def test_versions_accumulate_without_deleting(tmp_path, model):
    store = ProfileStore(tmp_path / "profiles")
    first = store.save_new_version(make_profile(model))
    second = store.save_new_version(with_flag(first, "-c", 32768))
    assert (first.version, second.version) == (1, 2)
    assert store.versions("bonsai2-27b") == [1, 2]
    assert store.get("bonsai2-27b", 1).flags["-c"] == 16384
    assert store.get("bonsai2-27b").flags["-c"] == 32768


def test_list_latest_returns_newest_per_id(tmp_path, model):
    store = ProfileStore(tmp_path / "profiles")
    store.save_new_version(make_profile(model, "a"))
    store.save_new_version(with_flag(make_profile(model, "a"), "-c", 1))
    store.save_new_version(make_profile(model, "b"))
    latest = {p.id: p.version for p in store.list_latest()}
    assert latest == {"a": 2, "b": 1}


@pytest.mark.parametrize("bad_id", ["../x", "UPPER", "", "a" * 49, "has space"])
def test_invalid_id_rejected(tmp_path, model, bad_id):
    with pytest.raises(ValueError):
        ProfileStore(tmp_path).save_new_version(make_profile(model, bad_id))


def test_missing_model_rejected(tmp_path):
    profile = parse_command(["s.exe", "-m", str(tmp_path / "nope.gguf")], "x")
    with pytest.raises(ProfileError) as exc:
        ProfileStore(tmp_path / "profiles").save_new_version(profile)
    assert exc.value.code == "profile.model_missing"


def test_get_unknown_profile_raises(tmp_path):
    with pytest.raises(ProfileError) as exc:
        ProfileStore(tmp_path).get("ghost")
    assert exc.value.code == "profile.not_found"


def test_toml_is_human_readable(tmp_path, model):
    store = ProfileStore(tmp_path / "profiles")
    store.save_new_version(make_profile(model))
    text = (tmp_path / "profiles" / "bonsai2-27b" / "v1.toml").read_text(encoding="utf-8")
    assert "-c = 16384" in text
    assert "[flags]" in text


def test_missing_binary_rejected(tmp_path, model):
    # مراجعة C1: ملف الخادم الخاطئ يُرفض عند الحفظ بدل أن يفشل عند التشغيل
    profile = parse_command([str(tmp_path / "no-server.exe"), "-m", str(model)], "x")
    with pytest.raises(ProfileError) as exc:
        ProfileStore(tmp_path / "profiles").save_new_version(profile)
    assert exc.value.code == "profile.binary_missing"


def test_missing_mmproj_rejected(tmp_path, model):
    server = tmp_path / "llama-server.exe"
    server.write_bytes(b"MZ")
    profile = parse_command(
        [str(server), "-m", str(model), "--mmproj", str(tmp_path / "x.gguf")], "x"
    )
    with pytest.raises(ProfileError) as exc:
        ProfileStore(tmp_path / "profiles").save_new_version(profile)
    assert exc.value.code == "profile.mmproj_missing"
