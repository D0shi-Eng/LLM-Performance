from llmperf.shell.main import main, parse_options, resolve_token


def test_second_instance_exits_zero_without_launch():
    launched = []
    code = main(
        [],
        env={},
        acquire=lambda path: None,
        launch=lambda *a: launched.append(a),
        focus_existing=lambda: True,
    )
    assert code == 0
    assert launched == []


def test_second_instance_brings_existing_window_forward():
    # مراجعة M9: التشغيل الثاني كان يخرج بصمت فيظن المستخدم أن الأداة لم تفتح
    focused = []
    main(
        [],
        env={},
        acquire=lambda path: None,
        launch=lambda *a: None,
        focus_existing=lambda: focused.append(True) or True,
    )
    assert focused == [True]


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


def test_missing_streams_are_redirected_to_log_file(tmp_path, monkeypatch):
    import sys

    from llmperf.shell.main import ensure_streams

    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    log = ensure_streams(tmp_path / "logs")
    print("hello from pythonw")
    sys.stdout.flush()
    assert log is not None
    assert "hello from pythonw" in log.read_text(encoding="utf-8")
    for stream in {sys.stdout, sys.stderr}:
        stream.close()


def test_existing_streams_are_kept(tmp_path):
    from llmperf.shell.main import ensure_streams

    assert ensure_streams(tmp_path / "logs") is None
