import pytest

from llmperf.adapters.windows.power import GpuPowerDriver, PowerPlanDriver
from llmperf.domain.tweaks import TweakError
from tests.adapters.fake_nvml import FakeNvml, NVMLError


class PowerNvml(FakeNvml):
    def __init__(self, deny=False):
        super().__init__()
        self.limit_mw = 180000
        self.deny = deny

    def nvmlDeviceGetPowerManagementLimitConstraints(self, h):
        return 100000, 200000

    def nvmlDeviceGetPowerManagementDefaultLimit(self, h):
        return 180000

    def nvmlDeviceGetPowerManagementLimit(self, h):
        return self.limit_mw

    def nvmlDeviceSetPowerManagementLimit(self, h, mw):
        if self.deny:
            raise NVMLError("Insufficient Permissions")
        self.limit_mw = mw


def test_bounds_and_read_in_watts():
    driver = GpuPowerDriver(PowerNvml())
    assert driver.bounds() == (100, 200, 180)
    assert driver.read("") == 180


def test_write_within_card_limits():
    nvml = PowerNvml()
    GpuPowerDriver(nvml).write("", 150)
    assert nvml.limit_mw == 150000


@pytest.mark.parametrize("watts", [99, 201])
def test_write_outside_card_limits_is_refused(watts):
    with pytest.raises(TweakError) as info:
        GpuPowerDriver(PowerNvml()).write("", watts)
    error = info.value
    assert (error.code, error.params["min"], error.params["max"]) == (
        "tweak.out_of_range",
        100,
        200,
    )


def test_permission_failure_becomes_a_translatable_error():
    with pytest.raises(TweakError) as info:
        GpuPowerDriver(PowerNvml(deny=True)).write("", 150)
    assert info.value.code == "tweak.write_failed"


def test_power_plan_driver_delegates():
    activated = []
    driver = PowerPlanDriver(read=lambda: "guid-a", activate=lambda g: activated.append(g) or True)
    assert driver.read("") == "guid-a"
    driver.write("", "guid-b")
    assert activated == ["guid-b"]
