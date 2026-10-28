from llmperf.adapters.env_probe import parse_power_plan, probe_environment


def test_parse_power_plan_extracts_guid():
    text = "Power Scheme GUID: 381b4222-f694-41f0-9685-ff5bb260df2e  (متوازن)"
    assert parse_power_plan(text) == "381b4222-f694-41f0-9685-ff5bb260df2e"


def test_parse_power_plan_unknown_text():
    assert parse_power_plan("nothing here") == "unknown"


def test_probe_uses_injected_readers():
    fingerprint = probe_environment(
        build="b10683",
        profile_hash="abc",
        gpu=lambda: ("RTX 5060 Ti", "617.42"),
        ram=lambda: "4800",
        plan=lambda: "381b",
    )
    assert (fingerprint.gpu_name, fingerprint.driver, fingerprint.ram_mhz) == (
        "RTX 5060 Ti",
        "617.42",
        "4800",
    )


def test_failing_reader_becomes_unknown():
    def boom():
        raise OSError("no access")

    fingerprint = probe_environment(build="b", profile_hash="h", gpu=boom, ram=boom, plan=boom)
    assert (fingerprint.gpu_name, fingerprint.ram_mhz, fingerprint.power_plan) == ("unknown",) * 3
