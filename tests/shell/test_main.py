from llmperf.shell.main import main, parse_options, resolve_token


def test_second_instance_exits_zero_without_launch():
    launched = []
    code = main([], env={}, acquire=lambda path: None, launch=lambda *a: launched.append(a))
    assert code == 0
    assert launched == []


def test_token_env_ignored_without_fake():
    token = resolve_token({"LLMPERF_TOKEN": "fixed"}, fake=False)
    assert token != "fixed"
    assert len(token) >= 32


def test_token_env_used_in_fake_mode():
    assert resolve_token({"LLMPERF_TOKEN": "fixed"}, fake=True) == "fixed"


def test_parse_options_reads_fake_env_and_flags():
    options = parse_options(["--headless", "--port", "8765"], {"LLMPERF_FAKE": "1"})
    assert options.headless is True
    assert options.port == 8765
    assert options.fake is True


def test_parse_options_defaults():
    options = parse_options([], {})
    assert (options.headless, options.port, options.fake) == (False, None, False)
