import socket

from llmperf.shell.instance import acquire_single_instance
from llmperf.shell.server import find_free_port


def test_second_instance_rejected(tmp_path):
    lock = tmp_path / "app.lock"
    first = acquire_single_instance(lock)
    assert first is not None
    assert acquire_single_instance(lock) is None
    first.release()
    again = acquire_single_instance(lock)
    assert again is not None
    again.release()


def test_find_free_port_binds():
    port = find_free_port()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", port))
