"""اختبار السجل الحقيقي على مفتاح مؤقت خاص بالاختبار تحت HKCU يُحذف بعده."""

import contextlib
import uuid
import winreg

import pytest

from llmperf.adapters.windows.registry import WinRegistry

_ROOT = "Software\\LLMPerfTest"


@pytest.fixture
def scratch():
    path = f"{_ROOT}\\{uuid.uuid4().hex}"
    yield path
    for sub in (path + "\\Child", path, _ROOT):
        with contextlib.suppress(OSError):
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, sub)


def test_write_read_list_delete_round_trip(scratch):
    registry = WinRegistry()
    registry.write("HKCU", scratch, "Count", 7)
    registry.write("HKCU", scratch, "Name", "llama")
    registry.write("HKCU", scratch, "Flags", bytes([3, 0]))
    registry.write("HKCU", scratch + "\\Child", "X", 1)
    assert registry.read("HKCU", scratch, "Count") == 7
    assert registry.values("HKCU", scratch) == {"Count": 7, "Name": "llama", "Flags": bytes([3, 0])}
    assert registry.subkeys("HKCU", scratch) == ["Child"]
    registry.delete("HKCU", scratch, "Count")
    registry.delete("HKCU", scratch, "Count")
    assert registry.read("HKCU", scratch, "Count") is None


def test_missing_key_reads_as_empty(scratch):
    registry = WinRegistry()
    assert registry.read("HKCU", scratch, "Nope") is None
    assert registry.values("HKCU", scratch) == {}
    assert registry.subkeys("HKCU", scratch) == []


def test_booleans_must_be_mapped_explicitly(scratch):
    with pytest.raises(TypeError):
        WinRegistry().write("HKCU", scratch, "Flag", True)
