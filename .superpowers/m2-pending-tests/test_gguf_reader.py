import pytest

from llmperf.adapters.gguf_reader import GgufError, read_gguf_metadata
from tests.adapters.gguf_builder import HYBRID_ENTRIES, write_gguf


def test_reads_scalar_metadata(tmp_path):
    meta = read_gguf_metadata(write_gguf(tmp_path / "m.gguf", HYBRID_ENTRIES))
    assert meta["general.architecture"] == "qwen35"
    assert meta["qwen35.block_count"] == 64
    assert meta["qwen35.full_attention_interval"] == 4


def test_large_arrays_are_skipped_not_stored(tmp_path):
    meta = read_gguf_metadata(write_gguf(tmp_path / "m.gguf", HYBRID_ENTRIES))
    assert "tokenizer.ggml.tokens" not in meta


def test_bad_magic_raises(tmp_path):
    with pytest.raises(GgufError):
        read_gguf_metadata(write_gguf(tmp_path / "bad.gguf", HYBRID_ENTRIES, magic=b"NOPE"))


def test_truncated_file_raises(tmp_path):
    path = write_gguf(tmp_path / "m.gguf", HYBRID_ENTRIES)
    path.write_bytes(path.read_bytes()[:40])
    with pytest.raises(GgufError):
        read_gguf_metadata(path)
