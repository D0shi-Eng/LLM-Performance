import pytest

from llmperf.adapters.presentmon import (
    FrameCapturer,
    capture_argv,
    find_presentmon,
    is_signed_by_intel,
    read_frame_times,
)
from llmperf.adapters.windows.system_tools import powershell_exe, system_modules
from llmperf.domain.tweaks import TweakError


def tools(tmp_path, *names):
    folder = tmp_path / "tools"
    folder.mkdir()
    for name in names:
        (folder / name).write_bytes(b"MZ")
    return folder


def test_newest_presentmon_is_chosen(tmp_path):
    folder = tools(tmp_path, "PresentMon-2.5.0-x64.exe", "PresentMon-2.6.0-x64.exe", "other.exe")
    assert find_presentmon(folder).name == "PresentMon-2.6.0-x64.exe"
    assert find_presentmon(tmp_path) is None


def test_argv_is_fixed_except_process_duration_and_output(tmp_path):
    argv = capture_argv(tmp_path / "pm.exe", "cs2.exe", 30, tmp_path / "out.csv")
    assert argv[1:7] == [
        "--process_name",
        "cs2.exe",
        "--output_file",
        str(tmp_path / "out.csv"),
        "--timed",
        "30",
    ]
    assert "--terminate_after_timed" in argv and "--v1_metrics" in argv


def test_reads_v1_and_v2_columns(tmp_path):
    v1 = tmp_path / "v1.csv"
    v1.write_text(
        "Application,ProcessID,MsBetweenPresents\ncs2.exe,1,16.6\ncs2.exe,1,NA\ncs2.exe,1,17.0\n"
    )
    v2 = tmp_path / "v2.csv"
    v2.write_text("Application,FrameTime\ncs2.exe,8.3\n")
    assert read_frame_times(v1) == [16.6, 17.0]
    assert read_frame_times(v2) == [8.3]


def test_unknown_layout_reads_nothing(tmp_path):
    path = tmp_path / "x.csv"
    path.write_text("a,b\n1,2\n")
    assert read_frame_times(path) == []


@pytest.mark.parametrize(
    ("output", "trusted"),
    [
        ("Valid|CN=Intel Corporation, O=Intel Corporation, C=US", True),
        ("Valid|CN=Someone Else", False),
        ("HashMismatch|CN=Intel Corporation", False),
        ("", False),
    ],
)
def test_signature_must_be_valid_and_from_intel(tmp_path, output, trusted):
    seen = {}

    def run(argv, env):
        seen["env"] = env["LLMPERF_SIGNED_FILE"]
        seen["modules"] = env["PSModulePath"]
        seen["argv"] = argv
        return output

    assert is_signed_by_intel(tmp_path / "pm.exe", run) is trusted
    # المسار لا يدخل نص أمر PowerShell أبدًا
    assert str(tmp_path) not in " ".join(seen["argv"])
    assert seen["env"] == str(tmp_path / "pm.exe")
    assert seen["argv"][0] == powershell_exe()
    assert seen["modules"] == system_modules()


def test_capturer_refuses_missing_or_untrusted_binary(tmp_path):
    empty = tmp_path / "none"
    empty.mkdir()
    capturer = FrameCapturer(
        empty, tmp_path / "caps", verify=lambda exe: True, launch=lambda argv: None
    )
    with pytest.raises(TweakError) as missing:
        capturer.start("cs2.exe", 30)
    assert missing.value.code == "capture.unavailable"
    untrusted = FrameCapturer(
        tools(tmp_path, "PresentMon-2.6.0-x64.exe"), tmp_path / "caps", verify=lambda exe: False
    )
    with pytest.raises(TweakError) as refused:
        untrusted.start("cs2.exe", 30)
    assert refused.value.code == "capture.untrusted"


def test_capturer_launches_and_names_the_file(tmp_path):
    launched = []
    capturer = FrameCapturer(
        tools(tmp_path, "PresentMon-2.6.0-x64.exe"),
        tmp_path / "caps",
        verify=lambda exe: True,
        launch=launched.append,
        clock=lambda: 1_700_000_000,
    )
    name = capturer.start("cs2.exe", 20)
    assert name.endswith("_cs2.exe.csv")
    assert launched[0][launched[0].index("--output_file") + 1] == str(tmp_path / "caps" / name)


def test_capturer_runs_a_verified_copy_from_the_protected_folder(tmp_path):
    """المصدر في مجلد يكتبه المستخدم؛ المساعد ينسخه لمجلد محمي ويفحص النسخة ويشغّلها هي."""
    source = tools(tmp_path, "PresentMon-2.6.0-x64.exe")
    (source / "PresentMon-2.6.0-x64.exe").write_bytes(b"MZ-intel")
    protected = tmp_path / "protected"
    verified, launched = [], []
    capturer = FrameCapturer(
        source,
        tmp_path / "caps",
        verify=lambda exe: verified.append(exe) or True,
        launch=launched.append,
        protected_tools=protected,
    )
    capturer.start("cs2.exe", 20)
    copy = protected / "PresentMon-2.6.0-x64.exe"
    assert verified == [copy]
    assert launched[0][0] == str(copy)
    assert copy.read_bytes() == b"MZ-intel"


def test_capturer_refuses_an_untrusted_copy_and_does_not_launch(tmp_path):
    launched = []
    capturer = FrameCapturer(
        tools(tmp_path, "PresentMon-2.6.0-x64.exe"),
        tmp_path / "caps",
        verify=lambda exe: False,
        launch=launched.append,
        protected_tools=tmp_path / "protected",
    )
    with pytest.raises(TweakError) as refused:
        capturer.start("cs2.exe", 20)
    assert refused.value.code == "capture.untrusted"
    assert launched == []
    assert not (tmp_path / "protected" / "PresentMon-2.6.0-x64.exe").exists()
