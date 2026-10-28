"""قارئ البيانات الوصفية لملفات GGUF (الرأس + أزواج المفتاح/القيمة فقط).

لا نقرأ معلومات الموترات أبدًا، لذلك يعمل القارئ مع أنواع التكميم المخصصة
(مثل PQ2_0) التي تُفشل المكتبات العامة.
"""

from __future__ import annotations

import struct
from pathlib import Path
from typing import BinaryIO

_MAGIC = b"GGUF"
_MAX_STORED_ARRAY = 64

# نوع القيمة ← (صيغة struct، الحجم بالبايت)
_SCALARS: dict[int, tuple[str, int]] = {
    0: ("<B", 1),
    1: ("<b", 1),
    2: ("<H", 2),
    3: ("<h", 2),
    4: ("<I", 4),
    5: ("<i", 4),
    6: ("<f", 4),
    7: ("<?", 1),
    10: ("<Q", 8),
    11: ("<q", 8),
    12: ("<d", 8),
}
_STRING = 8
_ARRAY = 9

# علامة لمصفوفة كبيرة تجاوزناها؛ لا تظهر في النتيجة
_SKIPPED = object()


class GgufError(ValueError):
    """الملف ليس GGUF صالحًا أو مقطوع."""


def read_gguf_metadata(path: Path) -> dict[str, object]:
    with path.open("rb") as stream:
        if stream.read(4) != _MAGIC:
            raise GgufError(f"not a GGUF file: {path.name}")
        _version, _tensor_count, kv_count = _unpack(stream, "<IQQ", 20)
        entries = (_read_entry(stream) for _ in range(kv_count))
        return {key: value for key, value in entries if value is not _SKIPPED}


def _read_entry(stream: BinaryIO) -> tuple[str, object]:
    key = _read_string(stream)
    (kind,) = _unpack(stream, "<I", 4)
    return key, _read_value(stream, kind)


def _read_value(stream: BinaryIO, kind: int) -> object:
    if kind in _SCALARS:
        fmt, size = _SCALARS[kind]
        return _unpack(stream, fmt, size)[0]
    if kind == _STRING:
        return _read_string(stream)
    if kind == _ARRAY:
        item_kind, count = _unpack(stream, "<IQ", 12)
        items = [_read_value(stream, item_kind) for _ in range(count)]
        # المصفوفات الكبيرة (مفردات المُرمِّز) تُقرأ لتجاوزها ولا تُخزَّن
        return items if count <= _MAX_STORED_ARRAY else _SKIPPED
    raise GgufError(f"unknown GGUF value type {kind}")


def _read_string(stream: BinaryIO) -> str:
    (length,) = _unpack(stream, "<Q", 8)
    data = stream.read(length)
    if len(data) != length:
        raise GgufError("truncated string")
    return data.decode("utf-8", errors="replace")


def _unpack(stream: BinaryIO, fmt: str, size: int) -> tuple:
    data = stream.read(size)
    if len(data) != size:
        raise GgufError("truncated GGUF header")
    return struct.unpack(fmt, data)
