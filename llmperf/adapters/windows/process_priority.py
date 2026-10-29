"""أولوية دائمة لبرنامج باسم ملفه عبر Image File Execution Options\\PerfOptions.

ويندوز يطبّقها عند كل تشغيل للبرنامج؛ لا Realtime أبدًا لأنها قد تجمّد النظام.
"""

from __future__ import annotations

from llmperf.domain.ports import Registry
from llmperf.domain.tweaks import TweakValue

IFEO_PATH = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options"
_VALUE = "CpuPriorityClass"
_CLASSES = {"normal": 2, "above_normal": 6, "high": 3}
_NAMES = {code: name for name, code in _CLASSES.items()}
# خادم النماذج يظهر دائمًا حتى قبل وضع أي قاعدة له
DEFAULT_TARGETS = ("llama-server.exe",)


class ProcessPriorityDriver:
    def __init__(self, registry: Registry) -> None:
        self._registry = registry

    def targets(self) -> list[str]:
        ruled = [
            exe
            for exe in self._registry.subkeys("HKLM", IFEO_PATH)
            if self._registry.read("HKLM", _perf_path(exe), _VALUE) is not None
        ]
        return sorted({*DEFAULT_TARGETS, *ruled}, key=str.lower)

    def read(self, target: str) -> TweakValue:
        raw = self._registry.read("HKLM", _perf_path(target), _VALUE)
        return _NAMES.get(raw) if isinstance(raw, int) else None

    def write(self, target: str, value: TweakValue) -> None:
        if value is None:
            self._registry.delete("HKLM", _perf_path(target), _VALUE)
            return
        self._registry.write("HKLM", _perf_path(target), _VALUE, _CLASSES[str(value)])


def _perf_path(exe: str) -> str:
    return f"{IFEO_PATH}\\{exe}\\PerfOptions"
