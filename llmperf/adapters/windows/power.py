"""خطة طاقة ويندوز وحد طاقة الكرت (NVML)."""

from __future__ import annotations

from collections.abc import Callable
from types import ModuleType
from typing import Any

import pynvml

from llmperf.adapters.env_probe import read_power_plan, set_power_plan
from llmperf.domain.tweaks import TweakError, TweakValue

_MW = 1000


class PowerPlanDriver:
    def __init__(
        self,
        read: Callable[[], str] = read_power_plan,
        activate: Callable[[str], bool] = set_power_plan,
    ) -> None:
        self._read = read
        self._activate = activate

    def read(self, target: str) -> TweakValue:
        return self._read()

    def write(self, target: str, value: TweakValue) -> None:
        self._activate(str(value))


class GpuPowerDriver:
    """حد الطاقة بالواط ضمن ما يسمح به تعريف NVIDIA؛ الكتابة تحتاج صلاحيات مدير."""

    def __init__(self, nvml: ModuleType | Any = pynvml, index: int = 0) -> None:
        self._nvml = nvml
        self._index = index
        self._initialized = False

    def bounds(self) -> tuple[int, int, int] | None:
        try:
            handle = self._handle()
            low, high = self._nvml.nvmlDeviceGetPowerManagementLimitConstraints(handle)
            default = self._nvml.nvmlDeviceGetPowerManagementDefaultLimit(handle)
        except self._nvml.NVMLError:
            return None
        return low // _MW, high // _MW, default // _MW

    def read(self, target: str) -> TweakValue:
        try:
            return round(self._nvml.nvmlDeviceGetPowerManagementLimit(self._handle()) / _MW)
        except self._nvml.NVMLError as exc:
            raise TweakError("tweak.read_failed", reason=str(exc)) from exc

    def write(self, target: str, value: TweakValue) -> None:
        limits = self.bounds()
        if limits is None:
            raise TweakError("tweak.read_failed", reason="NVML unavailable")
        low, high, _ = limits
        watts = int(value or 0)
        if not low <= watts <= high:
            raise TweakError("tweak.out_of_range", tweak="gpu_power_limit", min=low, max=high)
        try:
            self._nvml.nvmlDeviceSetPowerManagementLimit(self._handle(), watts * _MW)
        except self._nvml.NVMLError as exc:
            raise TweakError("tweak.write_failed", reason=str(exc)) from exc

    def _handle(self) -> Any:
        if not self._initialized:
            self._nvml.nvmlInit()
            self._initialized = True
        return self._nvml.nvmlDeviceGetHandleByIndex(self._index)
