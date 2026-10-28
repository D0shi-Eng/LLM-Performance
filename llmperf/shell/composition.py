"""جذر التركيب: المكان الوحيد الذي يربط المحوّلات الحقيقية أو الوهمية بالخدمات."""

from __future__ import annotations

import time

import httpx
from fastapi import FastAPI

from llmperf.adapters.gguf_reader import read_gguf_metadata
from llmperf.adapters.host_metrics import PsutilHost
from llmperf.adapters.llama_http import LlamaHttp
from llmperf.adapters.llama_probe import LlamaServerProbe
from llmperf.adapters.llama_process import JobProcessLauncher
from llmperf.adapters.notifier import TrayNotifier
from llmperf.adapters.nvml_gpu import NvmlGpu
from llmperf.adapters.process_scan import find_llama_servers, port_owner
from llmperf.adapters.profile_store import ProfileStore
from llmperf.adapters.settings_store import SettingsStore
from llmperf.adapters.switchable_probe import SwitchableServerProbe
from llmperf.api.app import create_app
from llmperf.api.context import ApiContext
from llmperf.dev import fake_server
from llmperf.dev.fake_sources import FakeGpuSource, FakeHostSource, FakeServerProbe
from llmperf.domain.ports import GpuSource
from llmperf.domain.rate import GenerationRateTracker
from llmperf.domain.telemetry import ServerStatus
from llmperf.i18n.catalog import Catalog
from llmperf.services.fit_service import FitService, GpuTotals
from llmperf.services.log_buffer import LogBuffer
from llmperf.services.profile_importer import ProfileImporter
from llmperf.services.server_supervisor import ServerSupervisor, SupervisorDeps
from llmperf.services.telemetry_hub import TelemetryHub
from llmperf.services.thermal_guard import ThermalGuard
from llmperf.shell.paths import app_data_dir, ui_dist_dir
from llmperf.shell.tray_holder import TrayHolder

# الخادم الحالي على هذا الجهاز؛ يُراقب ولا يُلمس
EXTERNAL_SERVER_URL = "http://127.0.0.1:8080"


async def _no_running_jobs() -> None:
    """لا توجد قياسات قابلة للإلغاء قبل M3؛ مختبر الأداء سيسجّل هنا."""


def build_app(fake: bool, token: str, port: int, tray: TrayHolder) -> FastAPI:
    data = app_data_dir()
    client = httpx.AsyncClient()
    settings = SettingsStore(data / "settings.json")
    profiles = ProfileStore(data / "profiles")
    logs = LogBuffer()
    gpu: GpuSource = FakeGpuSource() if fake else NvmlGpu()

    if fake:
        probe = SwitchableServerProbe(lambda url, own: FakeServerProbe(), EXTERNAL_SERVER_URL)
        hub = TelemetryHub(gpu, FakeHostSource(), probe, now=time.time)
        if not profiles.list_latest():
            fake_server.seed_fake_profile(data / "fake-models", profiles.save_new_version)
    else:
        probe = SwitchableServerProbe(
            lambda url, own: LlamaServerProbe(
                LlamaHttp(url, client), url, own, GenerationRateTracker(), now=time.time
            ),
            EXTERNAL_SERVER_URL,
        )
        hub = TelemetryHub(gpu, PsutilHost(), probe, now=time.time)

    def gpu_totals() -> GpuTotals | None:
        latest = hub.latest()
        if latest is None or latest.gpu is None:
            return None
        return latest.gpu.vram_total_mb, latest.gpu.vram_used_mb

    fits = FitService(
        read_metadata=(lambda path: fake_server.FAKE_METADATA) if fake else read_gguf_metadata,
        gpu_totals=gpu_totals,
    )
    supervisor = _build_supervisor(fake, client, probe, logs, fits, gpu, settings)
    notifier = TrayNotifier(lambda: tray.icon, Catalog(), lambda: settings.load().lang)

    def thresholds() -> tuple[int, int]:
        current = settings.load()
        return current.warn_temp_c, current.stop_temp_c

    context = ApiContext(
        hub=hub,
        settings=settings,
        profiles=profiles,
        supervisor=supervisor,
        logs=logs,
        thermal=ThermalGuard(thresholds, supervisor, notifier, _no_running_jobs),
        fits=fits,
        importer=ProfileImporter(profiles, (lambda exclude: []) if fake else find_llama_servers),
    )
    return create_app(context, token, port, static_dir=ui_dist_dir())


def _build_supervisor(
    fake: bool,
    client: httpx.AsyncClient,
    probe: SwitchableServerProbe,
    logs: LogBuffer,
    fits: FitService,
    gpu: GpuSource,
    settings: SettingsStore,
) -> ServerSupervisor:
    holder: list[ServerSupervisor] = []

    def owned() -> set[int]:
        pid = holder[0].owned_pid() if holder else None
        return {pid} if pid else set()

    def external_servers(exclude: set[int]) -> list[object]:
        return list(find_llama_servers(exclude | owned()))

    async def health(url: str) -> ServerStatus:
        return await LlamaHttp(url, client).health()

    deps = SupervisorDeps(
        launcher=fake_server.FakeLauncher() if fake else JobProcessLauncher(),
        find_external=(lambda exclude: [])
        if fake
        else (lambda ex: find_llama_servers(ex | owned())),
        port_owner=(lambda port: None) if fake else port_owner,
        health=fake_server.fake_health if fake else health,
        probe=probe,
        logs=logs,
        fit_check=fits.check,
        sensor_ok=lambda: gpu.read() is not None,
        allow_without_sensor=lambda: settings.load().allow_without_sensor,
    )
    holder.append(ServerSupervisor(deps))
    return holder[0]
