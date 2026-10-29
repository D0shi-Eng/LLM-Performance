import json

import pytest

from llmperf.domain.helper_protocol import (
    MAX_MESSAGE,
    HelperRequest,
    HelperResponse,
    decode_request,
    decode_response,
    encode_request,
    encode_response,
)
from llmperf.domain.tweaks import TweakError


def code_of(raw: bytes) -> str:
    with pytest.raises(TweakError) as info:
        decode_request(raw)
    return info.value.code


def test_write_request_round_trips():
    request = HelperRequest("write", "process_priority", "llama-server.exe", "high")
    assert decode_request(encode_request(request)) == request


def test_restore_value_none_is_accepted():
    request = HelperRequest("write", "hags", "", None)
    assert decode_request(encode_request(request)) == request


@pytest.mark.parametrize("op", ["exec", "shell", "", "WRITE"])
def test_only_closed_list_of_operations(op):
    assert code_of(json.dumps({"op": op}).encode()) == "helper.bad_request"


def test_write_goes_through_catalog_validation():
    raw = json.dumps({"op": "write", "tweak": "process_priority", "target": "x", "value": "high"})
    assert code_of(raw.encode()) == "tweak.invalid_target"


def test_unknown_tweak_is_refused():
    raw = json.dumps({"op": "write", "tweak": "run_command", "target": "", "value": "calc"})
    assert code_of(raw.encode()) == "tweak.unknown"


@pytest.mark.parametrize("raw", [b"not json", b"[]", b'{"op": "ping", "extra": 1}', b"\xff"])
def test_malformed_requests_are_refused(raw):
    assert code_of(raw) == "helper.bad_request"


def test_oversized_message_is_refused():
    assert code_of(b" " * (MAX_MESSAGE + 1)) == "helper.bad_request"


def test_response_round_trips_with_params():
    response = HelperResponse(False, "tweak.out_of_range", {"min": 100, "max": 180})
    assert decode_response(encode_response(response)) == response


def test_capture_request_round_trips():
    request = HelperRequest("capture_frames", target="cs2.exe", value=30)
    assert decode_request(encode_request(request)) == request


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({"op": "capture_frames", "target": "../x.exe", "value": 30}, "helper.bad_request"),
        ({"op": "capture_frames", "target": "cs2.exe", "value": "30"}, "helper.bad_request"),
        ({"op": "capture_frames", "target": "cs2.exe", "value": 600}, "capture.invalid_duration"),
        (
            {"op": "capture_frames", "target": "cs2.exe", "value": 30, "tweak": "x"},
            "helper.bad_request",
        ),
    ],
)
def test_capture_request_is_strictly_bounded(body, code):
    assert code_of(json.dumps(body).encode()) == code
