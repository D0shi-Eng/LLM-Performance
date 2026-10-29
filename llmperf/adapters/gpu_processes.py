"""البرامج التي ترسم على الكرت الآن (NVML) بمساراتها ونسبة استخدامها للكرت.

منها تُقترح الألعاب بدل كتابة أسمائها يدويًا؛ أي خطأ يعني قائمة فارغة لأن الاقتراح ميزة مساعدة.
"""

from __future__ import annotations

from types import ModuleType
from typing import Any

import psutil
import pynvml

from llmperf.domain.games import GpuProcess


def graphics_processes(nvml: ModuleType | Any = pynvml, index: int = 0) -> list[GpuProcess]:
    try:
        nvml.nvmlInit()
        handle = nvml.nvmlDeviceGetHandleByIndex(index)
        pids = {proc.pid for proc in nvml.nvmlDeviceGetGraphicsRunningProcesses(handle)}
    except nvml.NVMLError:
        return []
    usage = _utilization(nvml, handle)
    found: list[GpuProcess] = []
    for pid in pids:
        try:
            process = psutil.Process(pid)
            name = process.name()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        found.append(GpuProcess(name, _path(process), usage.get(pid, 0)))
    return found


def _utilization(nvml: Any, handle: Any) -> dict[int, int]:
    # عينات الاستخدام لكل عملية منذ آخر ثوانٍ؛ قد لا تتوفر في بعض التعريفات
    try:
        samples = nvml.nvmlDeviceGetProcessUtilization(handle, 0)
    except nvml.NVMLError:
        return {}
    usage: dict[int, int] = {}
    for sample in samples:
        usage[sample.pid] = max(usage.get(sample.pid, 0), int(sample.smUtil))
    return usage


def _path(process: psutil.Process) -> str:
    try:
        return process.exe()
    except (psutil.AccessDenied, psutil.NoSuchProcess):
        return ""
