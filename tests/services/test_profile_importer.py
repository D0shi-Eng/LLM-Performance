from llmperf.adapters.process_scan import RunningServer
from llmperf.adapters.profile_store import ProfileStore
from llmperf.services.profile_importer import ProfileImporter


def make(tmp_path, running):
    model = tmp_path / "Ternary-Bonsai-2-27B-PQ2_0.gguf"
    model.write_bytes(b"GGUF")
    store = ProfileStore(tmp_path / "profiles")
    argv = ["llama-server.exe", "-m", str(model), "-c", "16384", *running]
    return ProfileImporter(store, lambda exclude: [RunningServer(pid=7, argv=argv)]), store


def test_import_uses_alias_and_enables_metrics(tmp_path):
    importer, store = make(tmp_path, ["--alias", "bonsai-2-27b"])
    assert importer.import_running(exclude_pids=set()) == ["bonsai-2-27b"]
    profile = store.get("bonsai-2-27b")
    assert profile.flags["--metrics"] is True
    assert profile.flags["-c"] == 16384


def test_import_without_alias_slugifies_model_name(tmp_path):
    importer, _ = make(tmp_path, [])
    assert importer.import_running(exclude_pids=set()) == ["ternary-bonsai-2-27b-pq2-0"]


def test_reimport_of_identical_command_adds_no_version(tmp_path):
    importer, store = make(tmp_path, ["--alias", "bonsai-2-27b"])
    importer.import_running(exclude_pids=set())
    importer.import_running(exclude_pids=set())
    assert store.versions("bonsai-2-27b") == [1]


def test_one_unusual_server_does_not_block_the_others(tmp_path):
    # مراجعة I8: خادم بلا -m أو بخيار مكرر يُتخطى مع سببه
    model = tmp_path / "good.gguf"
    model.write_bytes(b"GGUF")
    running = [
        RunningServer(pid=1, argv=["llama-server.exe", "-hf", "org/repo"]),
        RunningServer(pid=2, argv=["llama-server.exe", "-m", str(model), "--alias", "good"]),
        RunningServer(
            pid=3, argv=["llama-server.exe", "-m", str(model), "--lora", "a", "--lora", "b"]
        ),
    ]
    importer = ProfileImporter(ProfileStore(tmp_path / "profiles"), lambda exclude: running)
    result = importer.import_running_detailed(exclude_pids=set())
    assert result.imported == ["good"]
    assert [item.pid for item in result.skipped] == [1, 3]
    assert all(item.reason for item in result.skipped)


def test_non_latin_names_get_distinct_stable_ids(tmp_path):
    # مراجعة M2: اسمان عربيان مختلفان كانا يصبحان "model" فيندمجان في ملف واحد
    first = tmp_path / "نموذج-أول.gguf"
    second = tmp_path / "نموذج-ثان.gguf"
    for path in (first, second):
        path.write_bytes(b"GGUF")
    running = [
        RunningServer(pid=1, argv=["llama-server.exe", "-m", str(first)]),
        RunningServer(pid=2, argv=["llama-server.exe", "-m", str(second)]),
    ]
    importer = ProfileImporter(ProfileStore(tmp_path / "profiles"), lambda exclude: running)
    ids = importer.import_running(exclude_pids=set())
    assert len(set(ids)) == 2
    assert all(i.startswith("model-") for i in ids)
    assert importer.import_running(exclude_pids=set()) == ids
