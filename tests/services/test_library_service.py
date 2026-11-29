import contextlib
import threading
import time

import pytest

from llmperf.domain.library import (
    HubFile,
    HubModel,
    LibraryError,
    check_repo,
    fit_by_size,
    is_model_file,
)
from llmperf.services.library_service import LibraryDeps, LibraryService

GIB = 1024**3
FILES = [
    HubFile("model-Q4_K_M.gguf", int(5 * GIB), "sha"),
    HubFile("model-Q8_0.gguf", int(15.5 * GIB), "sha"),
    HubFile("model-BF16-00001-of-00002.gguf", 20 * GIB, "sha"),
    HubFile("mmproj-model-f16.gguf", GIB, "sha"),
    HubFile("README.md", 10, None),
]


class FakeHub:
    def __init__(self, error=None, gate=None):
        self.error = error
        self.gate = gate
        self.downloads = []

    def search(self, query, limit=20):
        return [HubModel("org/model-GGUF", 100, 5)]

    def files(self, repo):
        return FILES

    def download(self, repo, file, dest, progress, cancel):
        self.downloads.append((repo, file.path, dest))
        progress(file.size // 2, file.size)
        if self.gate:
            self.gate.wait(2)
        if cancel.is_set():
            raise LibraryError("library.cancelled")
        if self.error:
            raise LibraryError(self.error)


def make(tmp_path, hub=None, binary_known=True):
    hub = hub or FakeHub()
    created = []

    def create(path, name):
        created.append(path)
        return "model-q4-k-m" if binary_known else None

    service = LibraryService(
        LibraryDeps(hub, lambda: tmp_path / "models", lambda: (16311, 31900), create)
    )
    return service, hub, created


def wait_done(service):
    for _ in range(200):
        if service.state().status != "downloading":
            return service.state()
        time.sleep(0.01)
    raise AssertionError("download did not finish")


def test_fit_estimates_by_size():
    assert fit_by_size(5 * GIB, 16311, 31900) == "fits"
    assert fit_by_size(int(15.5 * GIB), 16311, 31900) == "tight"
    assert fit_by_size(30 * GIB, 16311, 31900) == "offload"
    assert fit_by_size(80 * GIB, 16311, 31900) == "too_big"


def test_only_single_file_models_are_listed():
    assert [f.path for f in FILES if is_model_file(f.path)] == [
        "model-Q4_K_M.gguf",
        "model-Q8_0.gguf",
    ]


def test_files_carry_fit(tmp_path):
    service, _, _ = make(tmp_path)
    assert [(f.path, f.fit) for f in service.files("org/model-GGUF")] == [
        ("model-Q4_K_M.gguf", "fits"),
        ("model-Q8_0.gguf", "tight"),
    ]


@pytest.mark.parametrize("query", ["", "a", "x" * 81, 5])
def test_invalid_queries(tmp_path, query):
    service, _, _ = make(tmp_path)
    with pytest.raises(LibraryError) as info:
        service.search(query)
    assert info.value.code == "library.invalid_query"


@pytest.mark.parametrize(
    ("repo", "path", "code"),
    [
        ("../etc", "model-Q4_K_M.gguf", "library.invalid_repo"),
        ("org/model-GGUF", "../../evil.gguf", "library.file_not_found"),
        ("org/model-GGUF", "mmproj-model-f16.gguf", "library.file_not_found"),
    ],
)
def test_downloads_only_listed_model_files(tmp_path, repo, path, code):
    service, hub, _ = make(tmp_path)
    with pytest.raises(LibraryError) as info:
        service.start(repo, path)
    assert info.value.code == code
    assert hub.downloads == []


def test_download_goes_to_repo_folder_and_creates_profile(tmp_path):
    service, hub, created = make(tmp_path)
    service.start("org/model-GGUF", "model-Q4_K_M.gguf")
    state = wait_done(service)
    assert (state.status, state.profile_id, state.done) == ("done", "model-q4-k-m", int(5 * GIB))
    assert hub.downloads[0][2] == tmp_path / "models" / "org__model-GGUF" / "model-Q4_K_M.gguf"
    assert created == [hub.downloads[0][2]]


def test_failure_and_unknown_binary_are_reported(tmp_path):
    service, _, _ = make(tmp_path, FakeHub(error="library.checksum_mismatch"))
    service.start("org/model-GGUF", "model-Q4_K_M.gguf")
    assert (wait_done(service).status, service.state().error) == (
        "failed",
        "library.checksum_mismatch",
    )
    plain, _, _ = make(tmp_path, binary_known=False)
    plain.start("org/model-GGUF", "model-Q4_K_M.gguf")
    assert wait_done(plain).profile_id is None


def test_one_download_at_a_time_and_cancel(tmp_path):
    gate = threading.Event()
    service, _, _ = make(tmp_path, FakeHub(gate=gate))
    service.start("org/model-GGUF", "model-Q4_K_M.gguf")
    with pytest.raises(LibraryError) as busy:
        service.start("org/model-GGUF", "model-Q8_0.gguf")
    assert busy.value.code == "library.busy"
    service.cancel()
    gate.set()
    assert wait_done(service).status == "cancelled"


@pytest.mark.parametrize(
    "repo", ["../etc", "org/..", "./org/m", "org/m/extra", ".org/m", "org/.m", "org/a..b", "org"]
)
def test_repo_names_cannot_escape(repo):
    with pytest.raises(LibraryError):
        check_repo(repo)


@pytest.mark.parametrize(
    "repo", ["unsloth/Qwen3-30B-A3B-GGUF", "bartowski/gemma-3-27b-it-GGUF", "a/b.c_d-e"]
)
def test_real_repo_names_pass(repo):
    assert check_repo(repo) == repo


class SlowListingHub(FakeHub):
    """قائمة الملفات تتأخر حتى يدخل طلبا تنزيل متزامنان معًا قبل أن يُسجَّل أي منهما."""

    def __init__(self):
        super().__init__(gate=threading.Event())
        self.barrier = threading.Barrier(2, timeout=0.5)

    def files(self, repo):
        with contextlib.suppress(threading.BrokenBarrierError):
            self.barrier.wait()
        return FILES


def test_concurrent_starts_allow_only_one_download(tmp_path):
    hub = SlowListingHub()
    service, _, _ = make(tmp_path, hub)
    outcomes = []

    def attempt(path):
        try:
            service.start("org/model-GGUF", path)
            outcomes.append("started")
        except LibraryError as exc:
            outcomes.append(exc.code)

    threads = [
        threading.Thread(target=attempt, args=(p,))
        for p in ("model-Q4_K_M.gguf", "model-Q8_0.gguf")
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(5)
    service.cancel()
    hub.gate.set()
    wait_done(service)
    assert sorted(outcomes) == ["library.busy", "started"]
    assert len(hub.downloads) == 1
