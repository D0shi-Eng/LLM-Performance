from types import SimpleNamespace

from llmperf.adapters.host_metrics import PsutilHost


class FakePsutil:
    def cpu_percent(self, interval=None, percpu=False):
        assert interval is None and percpu is True
        return [10.0, 20.0, 30.0, 40.0]

    def virtual_memory(self):
        return SimpleNamespace(total=32 * 2**30, available=4 * 2**30)

    def swap_memory(self):
        return SimpleNamespace(used=515 * 2**20)


def test_psutil_host_maps_fields():
    reading = PsutilHost(ps=FakePsutil()).read()
    assert reading.cpu_per_core == (10.0, 20.0, 30.0, 40.0)
    assert reading.cpu_pct == 25.0
    assert reading.ram_total_mb == 32768
    assert reading.ram_used_mb == 28672
    assert reading.swap_used_mb == 515
