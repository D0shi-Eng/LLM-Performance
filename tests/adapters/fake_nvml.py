"""محاكي بسيط لواجهة pynvml يكفي ما يستخدمه NvmlGpu."""

from types import SimpleNamespace


class NVMLError(Exception):
    pass


class NVMLError_NotSupported(NVMLError):  # الاسم مطابق لـpynvml
    pass


class FakeNvml:
    NVMLError = NVMLError
    NVMLError_NotSupported = NVMLError_NotSupported
    NVML_TEMPERATURE_GPU = 0
    NVML_CLOCK_GRAPHICS = 0
    NVML_CLOCK_MEM = 2
    nvmlMemory_v2 = 0x02000028

    def __init__(self, *, reasons=0x4, fan=57, legacy_only=False):
        self.init_calls = 0
        self.fail_next_init = 0
        self.fail_reads = 0
        self.reasons = reasons
        self.fan = fan
        if legacy_only:
            self.nvmlDeviceGetCurrentClocksThrottleReasons = lambda h: self.reasons
        else:
            self.nvmlDeviceGetCurrentClocksEventReasons = lambda h: self.reasons

    def nvmlInit(self):
        self.init_calls += 1
        if self.fail_next_init:
            self.fail_next_init -= 1
            raise NVMLError("init failed")

    def nvmlShutdown(self):
        pass

    def nvmlDeviceGetHandleByIndex(self, index):
        if self.fail_reads:
            self.fail_reads -= 1
            raise NVMLError("GPU is lost")
        return object()

    def nvmlDeviceGetName(self, h):
        return "NVIDIA GeForce RTX 5060 Ti"

    def nvmlDeviceGetUtilizationRates(self, h):
        return SimpleNamespace(gpu=96, memory=40)

    def nvmlDeviceGetMemoryInfo(self, h, version=None):
        # v1 يحسب ذاكرة التعريف المحجوزة ضمن used؛ v2 يفصلها مثل nvidia-smi
        if version is not None and version == getattr(self, "nvmlMemory_v2", None):
            return SimpleNamespace(used=7400 * 2**20, total=16311 * 2**20, reserved=261 * 2**20)
        return SimpleNamespace(used=7661 * 2**20, total=16311 * 2**20)

    def nvmlDeviceGetTemperature(self, h, sensor):
        return 62

    def nvmlDeviceGetPowerUsage(self, h):
        return 156240

    def nvmlDeviceGetEnforcedPowerLimit(self, h):
        return 180000

    def nvmlDeviceGetClockInfo(self, h, clock):
        return 2790 if clock == self.NVML_CLOCK_GRAPHICS else 13801

    def nvmlDeviceGetFanSpeed(self, h):
        if self.fan is None:
            raise NVMLError_NotSupported("no fan")
        return self.fan
