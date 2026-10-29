import json

from llmperf.domain.helper_protocol import HelperRequest, decode_response, encode_request
from llmperf.domain.tweaks import TweakError
from llmperf.helper.dispatcher import Dispatcher


class RecordingDriver:
    def __init__(self, error=None):
        self.writes = []
        self.error = error

    def read(self, target):
        return None

    def write(self, target, value):
        if self.error:
            raise self.error
        self.writes.append((target, value))


def make(driver=None, outcome="created"):
    driver = driver or RecordingDriver()
    return Dispatcher({"process_priority": driver, "hags": driver}, lambda: outcome), driver


def test_ping_answers_ok():
    dispatcher, _ = make()
    assert dispatcher.execute(encode_request(HelperRequest("ping"))).ok


def test_valid_write_reaches_the_driver():
    dispatcher, driver = make()
    request = HelperRequest("write", "process_priority", "llama-server.exe", "high")
    assert dispatcher.execute(encode_request(request)).ok
    assert driver.writes == [("llama-server.exe", "high")]


def test_invalid_write_never_reaches_the_driver():
    dispatcher, driver = make()
    raw = json.dumps(
        {"op": "write", "tweak": "process_priority", "target": "../x", "value": "high"}
    )
    response = dispatcher.execute(raw.encode())
    assert (response.ok, response.code) == (False, "tweak.invalid_target")
    assert driver.writes == []


def test_driver_errors_become_responses():
    dispatcher, _ = make(RecordingDriver(TweakError("tweak.out_of_range", min=1, max=2)))
    response = dispatcher.execute(encode_request(HelperRequest("write", "hags", "", True)))
    assert (response.code, response.params) == ("tweak.out_of_range", {"min": 1, "max": 2})


def test_os_errors_become_write_failed():
    dispatcher, _ = make(RecordingDriver(PermissionError("denied")))
    response = dispatcher.execute(encode_request(HelperRequest("write", "hags", "", True)))
    assert response.code == "tweak.write_failed"


def test_restore_point_outcomes():
    ok, _ = make(outcome="recent")
    assert ok.execute(encode_request(HelperRequest("restore_point"))).params == {
        "outcome": "recent"
    }
    failed, _ = make(outcome="failed")
    assert failed.execute(encode_request(HelperRequest("restore_point"))).code == (
        "restore_point.failed"
    )


def test_handle_returns_encoded_bytes():
    dispatcher, _ = make()
    assert decode_response(dispatcher.handle(b"garbage")).code == "helper.bad_request"


def test_capture_is_forwarded_with_validated_values():
    calls = []
    dispatcher = Dispatcher(
        {}, lambda: "created", lambda proc, sec: calls.append((proc, sec)) or "f.csv"
    )
    response = dispatcher.execute(
        encode_request(HelperRequest("capture_frames", target="cs2.exe", value=20))
    )
    assert (response.ok, response.params, calls) == (True, {"file": "f.csv"}, [("cs2.exe", 20)])


def test_capture_errors_and_missing_capturer():
    def refuse(proc, sec):
        raise TweakError("capture.untrusted")

    request = encode_request(HelperRequest("capture_frames", target="cs2.exe", value=20))
    assert Dispatcher({}, lambda: "x", refuse).execute(request).code == "capture.untrusted"
    assert Dispatcher({}, lambda: "x").execute(request).code == "capture.unavailable"
