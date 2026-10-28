import socket
import sys
import time
from types import SimpleNamespace

import psutil

from llmperf.adapters.llama_process import JobProcessLauncher
from llmperf.adapters.process_scan import find_llama_servers, port_owner

SLEEPER = [sys.executable, "-c", "print('hello', flush=True); import time; time.sleep(30)"]


def wait_until(predicate, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.05)
    return False


def test_launch_streams_output_to_sink():
    lines: list[str] = []
    launcher = JobProcessLauncher()
    process = launcher.launch(SLEEPER, lines.append)
    try:
        assert wait_until(lambda: "hello" in lines)
        assert process.poll() is None
    finally:
        process.terminate_and_wait(10)
        launcher.close()


def test_terminate_and_wait_returns_exit_code():
    launcher = JobProcessLauncher()
    process = launcher.launch(SLEEPER, lambda line: None)
    code = process.terminate_and_wait(10)
    launcher.close()
    assert code is not None
    assert process.poll() is not None


def test_poll_reports_natural_exit():
    launcher = JobProcessLauncher()
    process = launcher.launch([sys.executable, "-c", "raise SystemExit(3)"], lambda line: None)
    assert wait_until(lambda: process.poll() == 3)
    launcher.close()


def test_job_close_kills_child():
    launcher = JobProcessLauncher()
    process = launcher.launch(SLEEPER, lambda line: None)
    pid = process.pid
    launcher.close()
    assert wait_until(lambda: not psutil.pid_exists(pid))
    # جمع حالة الخروج حتى لا يبقى كائن العملية معلقًا
    assert process.poll() is not None


def test_port_owner_names_listening_process():
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        owner = port_owner(server.getsockname()[1])
    assert owner is not None and owner.lower().startswith("python")


def test_port_owner_free_port_is_none():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        free = probe.getsockname()[1]
    assert port_owner(free) is None


def test_find_llama_servers_filters_and_excludes(monkeypatch):
    processes = [
        SimpleNamespace(
            info={"pid": 10, "name": "llama-server.exe", "cmdline": ["llama-server.exe", "-m", "a"]}
        ),
        SimpleNamespace(
            info={"pid": 11, "name": "llama-server.exe", "cmdline": ["llama-server.exe"]}
        ),
        SimpleNamespace(info={"pid": 12, "name": "python.exe", "cmdline": ["python.exe"]}),
    ]
    monkeypatch.setattr(psutil, "process_iter", lambda attrs: iter(processes))
    found = find_llama_servers(exclude_pids={11})
    assert [(s.pid, s.argv) for s in found] == [(10, ["llama-server.exe", "-m", "a"])]
