"""يبني ملف GGUF صغيرًا (رأس + بيانات وصفية فقط) لاختبار القارئ."""

import struct
from pathlib import Path

UINT32, INT32, FLOAT32, BOOL, STRING, ARRAY, UINT64 = 4, 5, 6, 7, 8, 9, 10


def _string(text: str) -> bytes:
    data = text.encode()
    return struct.pack("<Q", len(data)) + data


def _value(kind: int, value) -> bytes:
    if kind == UINT32:
        return struct.pack("<I", value)
    if kind == INT32:
        return struct.pack("<i", value)
    if kind == FLOAT32:
        return struct.pack("<f", value)
    if kind == BOOL:
        return struct.pack("<?", value)
    if kind == STRING:
        return _string(value)
    if kind == UINT64:
        return struct.pack("<Q", value)
    item_kind, items = value
    body = b"".join(_value(item_kind, item) for item in items)
    return struct.pack("<IQ", item_kind, len(items)) + body


def write_gguf(path: Path, entries: list[tuple[str, int, object]], magic=b"GGUF") -> Path:
    blob = magic + struct.pack("<IQQ", 3, 0, len(entries))
    for key, kind, value in entries:
        blob += _string(key) + struct.pack("<I", kind) + _value(kind, value)
    path.write_bytes(blob)
    return path


HYBRID_ENTRIES = [
    ("general.architecture", STRING, "qwen35"),
    ("qwen35.block_count", UINT32, 64),
    ("qwen35.attention.head_count", UINT32, 24),
    ("qwen35.attention.head_count_kv", UINT32, 4),
    ("qwen35.embedding_length", UINT32, 5120),
    ("qwen35.attention.key_length", UINT32, 256),
    ("qwen35.attention.value_length", UINT32, 256),
    ("qwen35.full_attention_interval", UINT32, 4),
    ("tokenizer.ggml.tokens", ARRAY, (STRING, [f"t{i}" for i in range(100)])),
]
