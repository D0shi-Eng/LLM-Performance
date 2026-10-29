import hashlib
import threading

import httpx
import pytest

from llmperf.adapters.hf_hub import HubClient
from llmperf.domain.library import HubFile, LibraryError

DATA = bytes(range(256)) * 4096  # 1 MiB
SHA = hashlib.sha256(DATA).hexdigest()


def hub(handler):
    return HubClient(httpx.Client(transport=httpx.MockTransport(handler)))


def test_search_asks_for_gguf_sorted_by_downloads():
    seen = {}

    def handler(request):
        seen.update(dict(request.url.params))
        assert request.url.host == "huggingface.co"
        return httpx.Response(200, json=[{"id": "org/model-GGUF", "downloads": 9, "likes": 2}])

    models = hub(handler).search("qwen")
    assert models[0].id == "org/model-GGUF"
    assert seen["filter"] == "gguf" and seen["sort"] == "downloads" and seen["search"] == "qwen"


def test_files_read_lfs_sha_and_skip_folders():
    tree = [
        {"type": "directory", "path": "sub"},
        {"type": "file", "path": "m-Q4_K_M.gguf", "size": 10, "lfs": {"oid": "abc", "size": 10}},
        {"type": "file", "path": "README.md", "size": 3},
    ]
    files = hub(lambda r: httpx.Response(200, json=tree)).files("org/m")
    assert files == [HubFile("m-Q4_K_M.gguf", 10, "abc"), HubFile("README.md", 3, None)]


def test_missing_repo_and_network_errors():
    with pytest.raises(LibraryError) as missing:
        hub(lambda r: httpx.Response(404)).files("org/none")
    assert missing.value.code == "library.repo_not_found"

    def fail(request):
        raise httpx.ConnectError("offline")

    with pytest.raises(LibraryError) as offline:
        hub(fail).search("qwen")
    assert offline.value.code == "library.hub_unreachable"


def serve_range(request):
    header = request.headers.get("range")
    if header:
        start = int(header.split("=")[1].rstrip("-"))
        return httpx.Response(206, content=DATA[start:])
    return httpx.Response(200, content=DATA)


def test_download_resumes_from_partial_file_and_verifies(tmp_path):
    dest = tmp_path / "m.gguf"
    (tmp_path / "m.gguf.part").write_bytes(DATA[:300_000])
    progress = []
    hub(serve_range).download(
        "org/m",
        HubFile("m.gguf", len(DATA), SHA),
        dest,
        lambda d, t: progress.append(d),
        threading.Event(),
    )
    assert dest.read_bytes() == DATA
    assert progress[-1] == len(DATA)
    assert not (tmp_path / "m.gguf.part").exists()


def test_server_ignoring_range_restarts_cleanly(tmp_path):
    dest = tmp_path / "m.gguf"
    (tmp_path / "m.gguf.part").write_bytes(b"x" * 1000)
    hub(lambda r: httpx.Response(200, content=DATA)).download(
        "org/m", HubFile("m.gguf", len(DATA), SHA), dest, lambda d, t: None, threading.Event()
    )
    assert dest.read_bytes() == DATA


def test_checksum_mismatch_deletes_partial(tmp_path):
    dest = tmp_path / "m.gguf"
    with pytest.raises(LibraryError) as info:
        hub(serve_range).download(
            "org/m",
            HubFile("m.gguf", len(DATA), "0" * 64),
            dest,
            lambda d, t: None,
            threading.Event(),
        )
    assert info.value.code == "library.checksum_mismatch"
    assert not dest.exists() and not (tmp_path / "m.gguf.part").exists()


def test_cancel_keeps_partial_for_resume(tmp_path):
    dest = tmp_path / "m.gguf"
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(LibraryError) as info:
        hub(serve_range).download(
            "org/m", HubFile("m.gguf", len(DATA), SHA), dest, lambda d, t: None, cancel
        )
    assert info.value.code == "library.cancelled"
    assert not dest.exists()
