from llmperf.adapters.discovery import DiscoveredServer, ListeningPort
from llmperf.services.discovery_service import DiscoveryService


def server(port, kind="llama.cpp"):
    return DiscoveredServer(
        url=f"http://127.0.0.1:{port}",
        port=port,
        kind=kind,
        process="p",
        pid=1,
        models=["m"],
        loaded=[],
        build=None,
    )


async def test_scan_probes_every_port_and_sorts_results():
    probed = []

    async def probe(port, process, pid):
        probed.append(port)
        return server(port) if port in (11434, 8080) else None

    service = DiscoveryService(
        scan_ports=lambda exclude: [ListeningPort(p, 1, "x") for p in (11434, 5000, 8080)],
        probe=probe,
    )
    found = await service.scan()
    assert sorted(probed) == [5000, 8080, 11434]
    assert [s.port for s in found] == [8080, 11434]


async def test_probe_failure_on_one_port_does_not_break_scan():
    async def probe(port, process, pid):
        if port == 5000:
            raise RuntimeError("weird server")
        return server(port)

    service = DiscoveryService(
        scan_ports=lambda exclude: [ListeningPort(p, 1, "x") for p in (5000, 8080)], probe=probe
    )
    assert [s.port for s in await service.scan()] == [8080]


async def test_last_result_is_cached():
    async def probe(port, process, pid):
        return server(port)

    service = DiscoveryService(
        scan_ports=lambda exclude: [ListeningPort(8080, 1, "x")], probe=probe
    )
    assert service.last() == []
    await service.scan()
    assert [s.port for s in service.last()] == [8080]
