"""قراءة كرت الشاشة عبر NVML مع تعافٍ تلقائي من أخطاء التعريف."""

from __future__ import annotations

import logging
from types import ModuleType
from typing import Any

import pynvml

from llmperf.domain.telemetry import GpuReading, decode_throttle_reasons

_log = logging.getLogger(__name__)
_MIB = 2**20


class NvmlGpu:
    """مصدر GpuSource: تهيئة كسولة، وأي خطأ يعيد None ويفرض إعادة التهيئة لاحقًا."""

    def __init__(self, nvml: ModuleType | Any = pynvml, index: int = 0) -> None:
        self._nvml = nvml
        self._index = index
        self._initialized = False
        self._unavailable = False

    def read(self) -> GpuReading | None:
        try:
            self._ensure_initialized()
            reading = self._read_device()
        except self._nvml.NVMLError as exc:
            # فقدان الكرت أو إعادة ضبط التعريف: نعيد التهيئة في القراءة التالية
            if not self._unavailable:
                # تحذير واحد لكل انقطاع، لا تحذير كل ثانية
                _log.warning("NVML unavailable: %s", exc)
                self._unavailable = True
            self._initialized = False
            return None
        if self._unavailable:
            _log.info("NVML recovered")
            self._unavailable = False
        return reading

    def _ensure_initialized(self) -> None:
        if not self._initialized:
            self._nvml.nvmlInit()
            self._initialized = True

    def _read_device(self) -> GpuReading:
        nvml = self._nvml
        handle = nvml.nvmlDeviceGetHandleByIndex(self._index)
        memory = self._read_memory(handle)
        return GpuReading(
            name=_as_text(nvml.nvmlDeviceGetName(handle)),
            util_pct=int(nvml.nvmlDeviceGetUtilizationRates(handle).gpu),
            vram_used_mb=int(memory.used // _MIB),
            vram_total_mb=int(memory.total // _MIB),
            temp_c=int(nvml.nvmlDeviceGetTemperature(handle, nvml.NVML_TEMPERATURE_GPU)),
            power_w=nvml.nvmlDeviceGetPowerUsage(handle) / 1000,
            power_limit_w=nvml.nvmlDeviceGetEnforcedPowerLimit(handle) / 1000,
            clock_gr_mhz=int(nvml.nvmlDeviceGetClockInfo(handle, nvml.NVML_CLOCK_GRAPHICS)),
            clock_mem_mhz=int(nvml.nvmlDeviceGetClockInfo(handle, nvml.NVML_CLOCK_MEM)),
            fan_pct=self._read_fan(handle),
            throttle=decode_throttle_reasons(self._read_throttle_mask(handle)),
        )

    def _read_memory(self, handle: Any) -> Any:
        # v2 يستثني ذاكرة التعريف المحجوزة فيطابق nvidia-smi (فرق ~260MB على RTX 5060 Ti)
        version = getattr(self._nvml, "nvmlMemory_v2", None)
        if version is None:
            return self._nvml.nvmlDeviceGetMemoryInfo(handle)
        return self._nvml.nvmlDeviceGetMemoryInfo(handle, version=version)

    def _read_fan(self, handle: Any) -> int | None:
        try:
            return int(self._nvml.nvmlDeviceGetFanSpeed(handle))
        except self._nvml.NVMLError_NotSupported:
            return None

    def _read_throttle_mask(self, handle: Any) -> int:
        # الاسم الحديث أولًا، ثم القديم المُهمل في إصدارات NVML السابقة
        getter = getattr(self._nvml, "nvmlDeviceGetCurrentClocksEventReasons", None)
        if getter is None:
            getter = self._nvml.nvmlDeviceGetCurrentClocksThrottleReasons
        return int(getter(handle))


def _as_text(value: str | bytes) -> str:
    return value.decode() if isinstance(value, bytes) else value
