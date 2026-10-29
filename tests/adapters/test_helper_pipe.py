"""ذهاب وإياب حقيقي عبر Named Pipe بين خيطين، بلا رفع صلاحيات."""

import threading
import uuid

from llmperf.adapters.helper.pipe import (
    PipeClient,
    current_user_sid,
    pipe_name,
    pipe_sddl,
    serve,
)
from llmperf.domain.helper_protocol import HelperRequest, HelperResponse, encode_response


def test_sddl_grants_only_system_admins_and_the_user():
    sddl = pipe_sddl("S-1-5-21-1")
    assert sddl.startswith("D:P(")
    assert "(A;;GRGW;;;S-1-5-21-1)" in sddl
    assert "WD" not in sddl and "AU" not in sddl
    assert sddl.endswith("S:(ML;;NW;;;ME)")


def test_pipe_name_is_per_user():
    assert pipe_name("S-1-5-21-9").endswith("LLMPerfHelper-S-1-5-21-9")


def test_round_trip_and_idle_shutdown():
    sid = current_user_sid()
    name = rf"\\.\pipe\LLMPerfTest-{uuid.uuid4().hex}"
    seen = []

    def handle(raw: bytes) -> bytes:
        seen.append(raw)
        return encode_response(HelperResponse(True, params={"echo": len(raw)}))

    stop = threading.Event()
    server = threading.Thread(target=serve, args=(name, pipe_sddl(sid), handle, stop, 30.0))
    server.start()
    try:
        client = PipeClient(name, timeout_ms=5000)
        first = client.call(HelperRequest("ping"))
        second = client.call(HelperRequest("write", "hags", "", True))
    finally:
        stop.set()
        server.join(timeout=5)
    assert first.ok and second.ok
    assert len(seen) == 2
    assert not server.is_alive()


def test_missing_helper_is_reported_not_raised():
    client = PipeClient(rf"\\.\pipe\LLMPerfMissing-{uuid.uuid4().hex}", timeout_ms=50)
    response = client.call(HelperRequest("ping"))
    assert (response.ok, response.code) == (False, "helper.unavailable")


def test_server_stops_itself_when_idle():
    name = rf"\\.\pipe\LLMPerfIdle-{uuid.uuid4().hex}"
    stop = threading.Event()
    server = threading.Thread(
        target=serve, args=(name, pipe_sddl(current_user_sid()), lambda raw: b"{}", stop, 1.0)
    )
    server.start()
    server.join(timeout=5)
    assert not server.is_alive()
