from pathlib import Path

from llmperf.domain.profile import (
    ModelProfile,
    build_argv,
    parse_command,
    profile_hash,
    with_flag,
)

BONSAI = "D:\\Bonsi\\Bonsai-demo"
MESSAGE = (
    "Finish this deliberation. Give the answer or make the next necessary tool call "
    "using the evidence already available."
)
# أمر Bonsai كما التُقط من الجهاز في 2026-10-28
BONSAI_ARGV = [
    f"{BONSAI}\\bin\\cuda\\llama-server.exe",
    "-m",
    f"{BONSAI}\\models\\bonsai2-gguf\\27B\\Ternary-Bonsai-2-27B-PQ2_0.gguf",
    "--host",
    "127.0.0.1",
    "--port",
    "8080",
    "-ngl",
    "99",
    "-fa",
    "on",
    "-c",
    "16384",
    "-np",
    "1",
    "--temp",
    "1.0",
    "--top-p",
    "0.95",
    "--top-k",
    "20",
    "--jinja",
    "--reasoning-effort",
    "medium",
    "--reasoning-budget",
    "2048",
    "--reasoning-budget-message",
    MESSAGE,
    "--mmproj",
    f"{BONSAI}\\models\\bonsai2-gguf\\27B\\Ternary-Bonsai-2-27B-mmproj-Q8_0.gguf",
    "--no-mmproj-offload",
    "--cache-type-k",
    "q4_0",
    "--cache-type-v",
    "q4_0",
    "--webui-config-file",
    f"{BONSAI}\\scripts\\webui-config.json",
    "--alias",
    "bonsai-2-27b",
]


def test_roundtrip_bonsai_command():
    profile = parse_command(BONSAI_ARGV, "bonsai2-27b")
    assert parse_command(build_argv(profile), "bonsai2-27b") == profile
    assert profile.model.name == "Ternary-Bonsai-2-27B-PQ2_0.gguf"
    assert profile.mmproj is not None and profile.mmproj.name.endswith("mmproj-Q8_0.gguf")
    assert profile.port == 8080
    assert profile.flags["--reasoning-budget-message"] == MESSAGE
    assert profile.flags["-c"] == 16384
    assert profile.flags["--temp"] == "1.0"
    assert profile.flags["--jinja"] is True
    assert sorted(build_argv(profile)) == sorted(BONSAI_ARGV)


def test_negative_value_is_value():
    profile = parse_command(["llama-server.exe", "-m", "m.gguf", "--seed", "-1"], "x")
    assert profile.flags == {"--seed": -1}


def test_boolean_flag():
    profile = parse_command(["llama-server.exe", "-m", "m.gguf", "--metrics", "-c", "4096"], "x")
    assert profile.flags == {"--metrics": True, "-c": 4096}


def test_false_flag_omitted():
    base = parse_command(["s.exe", "-m", "m.gguf", "--metrics"], "x")
    profile = with_flag(base, "--metrics", False)
    assert "--metrics" not in build_argv(profile)


def test_with_flag_none_removes_key():
    profile = parse_command(["s.exe", "-m", "m.gguf", "-c", "4096"], "x")
    assert "-c" not in with_flag(profile, "-c", None).flags


def test_defaults_when_host_and_port_missing():
    profile = parse_command(["s.exe", "-m", "m.gguf"], "x")
    assert (profile.host, profile.port, profile.mmproj) == ("127.0.0.1", 8080, None)


def test_profile_hash_stable_and_sensitive():
    profile = parse_command(BONSAI_ARGV, "bonsai2-27b")
    again = parse_command(BONSAI_ARGV, "bonsai2-27b")
    assert profile_hash(profile) == profile_hash(again)
    assert len(profile_hash(profile)) == 12
    assert profile_hash(with_flag(profile, "-c", 32768)) != profile_hash(profile)


def test_profile_is_value_object():
    profile = ModelProfile(
        id="x",
        version=1,
        binary=Path("s.exe"),
        model=Path("m.gguf"),
        mmproj=None,
        host="127.0.0.1",
        port=8080,
        load_timeout_s=180,
        flags={"-c": 4096},
    )
    assert build_argv(profile) == [
        "s.exe",
        "-m",
        "m.gguf",
        "--host",
        "127.0.0.1",
        "--port",
        "8080",
        "-c",
        "4096",
    ]


def test_wildcard_host_is_reached_through_loopback():
    # مراجعة I6: الاتصال بـ 0.0.0.0 يفشل على ويندوز
    for host in ("0.0.0.0", "::"):
        profile = parse_command(["s.exe", "-m", "m.gguf", "--host", host, "--port", "8090"], "x")
        assert profile.base_url == "http://127.0.0.1:8090"
        assert profile.host == host


def test_equals_form_is_parsed_like_separate_value():
    # مراجعة I7: --port=8081 كان يُخزن خيارًا بلا قيمة
    profile = parse_command(["s.exe", "--model=m.gguf", "--port=8081", "--ctx-size=4096"], "x")
    assert (profile.port, str(profile.model)) == (8081, "m.gguf")
    assert profile.flags == {"--ctx-size": 4096}


def test_repeated_flags_are_rejected_instead_of_silently_dropped():
    import pytest

    with pytest.raises(ValueError, match="--lora"):
        parse_command(["s.exe", "-m", "m.gguf", "--lora", "a.gguf", "--lora", "b.gguf"], "x")
