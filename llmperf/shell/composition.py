"""جذر التركيب: المكان الوحيد الذي يربط المحوّلات الحقيقية أو الوهمية بالخدمات."""

from __future__ import annotations

import sys
import time
from collections.abc import Callable
from functools import partial
from pathlib import Path

import httpx
import psutil
from fastapi import FastAPI

from llmperf.adapters.bench_client import CompletionClient
from llmperf.adapters.chat_stream import stream_chat
from llmperf.adapters.discovery import listening_ports, probe_port
from llmperf.adapters.env_probe import (
    probe_environment,
    read_power_plan,
    read_ram_info,
    set_power_plan,
)
from llmperf.adapters.gguf_reader import read_gguf_metadata
from llmperf.adapters.gpu_processes import graphics_processes
from llmperf.adapters.helper.install import helper_home, helper_pythonw
from llmperf.adapters.helper.pipe import PipeClient, current_user_sid, pipe_name
from llmperf.adapters.helper.task import request_elevated, run_task, task_is_current
from llmperf.adapters.hf_hub import HubClient
from llmperf.adapters.host_metrics import PsutilHost
from llmperf.adapters.journal_store import JournalStore
from llmperf.adapters.llama_http import LlamaHttp
from llmperf.adapters.llama_probe import LlamaServerProbe
from llmperf.adapters.llama_process import JobProcessLauncher
from llmperf.adapters.notifier import TrayNotifier
from llmperf.adapters.nvml_gpu import NvmlGpu
from llmperf.adapters.presentmon import find_presentmon, is_capturing, read_frame_times
from llmperf.adapters.process_names import running_process_names
from llmperf.adapters.process_scan import find_llama_servers, port_owner
from llmperf.adapters.profile_store import ProfileStore
from llmperf.adapters.results_store import ResultsStore
from llmperf.adapters.session_meta import SessionMetaStore
from llmperf.adapters.settings_store import SettingsStore
from llmperf.adapters.switchable_probe import SwitchableServerProbe
from llmperf.adapters.windows.drivers import build_drivers
from llmperf.adapters.windows.registry import WinRegistry
from llmperf.api.app import create_app
from llmperf.api.context import ApiContext
from llmperf.dev import fake_chat, fake_server
from llmperf.dev.fake_control import build_fake_control
from llmperf.dev.fake_hub import FakeHub
from llmperf.dev.fake_sources import FakeGpuSource, FakeHostSource, FakeServerProbe
from llmperf.domain.library import profile_id_for
from llmperf.domain.ports import GpuSource
from llmperf.domain.profile import parse_command
from llmperf.domain.rate import GenerationRateTracker
from llmperf.domain.session_sensors import SensorSummary, summarize
from llmperf.domain.telemetry import ServerStatus
from llmperf.i18n.catalog import Catalog
from llmperf.services.activity_log import attach_activity_log
from llmperf.services.advisor_service import AdvisorService, MachineFacts
from llmperf.services.bench_lab import BenchLab, BenchLabDeps, ServerInfo
from llmperf.services.capture_service import CaptureService, SensorWindow
from llmperf.services.chat_service import ChatService
from llmperf.services.discovery_service import DiscoveryService
from llmperf.services.fit_service import FitService, GpuTotals
from llmperf.services.game_booster import GameBooster
from llmperf.services.game_watcher import GameSettings, GameWatcher
from llmperf.services.helper_service import HelperDeps, HelperService
from llmperf.services.library_service import LibraryDeps, LibraryService
from llmperf.services.log_buffer import LogBuffer
from llmperf.services.preset_service import PresetService
from llmperf.services.profile_importer import ProfileImporter
from llmperf.services.server_supervisor import ServerSupervisor, SupervisorDeps
from llmperf.services.telemetry_hub import TelemetryHub
from llmperf.services.thermal_guard import ThermalGuard
from llmperf.services.tuner import Tuner, TunerDeps
from llmperf.services.tweak_service import TweakService
from llmperf.shell.paths import app_data_dir, ui_dist_dir
from llmperf.shell.tray_holder import TrayHolder

# الخادم الحالي على هذا الجهاز؛ يُراقب ولا يُلمس
EXTERNAL_SERVER_URL = "http://127.0.0.1:8080"
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_HISTORY_S = 900


def build_app(fake: bool, token: str, port: int, tray: TrayHolder) -> FastAPI:
    data = app_data_dir()
    client = httpx.AsyncClient()
    settings = SettingsStore(data / "settings.json")
    profiles = ProfileStore(data / "profiles")
    logs = LogBuffer()
    activity = LogBuffer()
    attach_activity_log(activity)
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
    guard_holder: list[ThermalGuard] = []
    supervisor = _build_supervisor(
        fake,
        client,
        probe,
        logs,
        fits,
        gpu,
        settings,
        thermal_ok=lambda: guard_holder[0].allows_start() if guard_holder else True,
    )
    notifier = TrayNotifier(lambda: tray.icon, Catalog(), lambda: settings.load().lang)

    def thresholds() -> tuple[int, int]:
        current = settings.load()
        return current.warn_temp_c, current.stop_temp_c

    results = ResultsStore(data / "results.db")
    lab = _build_lab(fake, client, gpu, results)
    tuner = Tuner(TunerDeps(supervisor, lab, fits.evaluate, gpu, profiles, geometry=fits.geometry))

    async def cancel_jobs() -> None:
        # الإيقاف الحراري يلغي أي قياس أو ضبط قبل إيقاف الخادم
        tuner.cancel()
        lab.cancel()

    discovery = _build_discovery(fake, client, port)
    advisor = AdvisorService(
        latest=hub.latest,
        discovered=discovery.last,
        watched=lambda: probe.default_url,
        read_facts=fake_server.fake_machine_facts if fake else _read_machine_facts,
        set_power_plan=fake_server.fake_set_power_plan if fake else set_power_plan,
    )

    guard = ThermalGuard(thresholds, supervisor, notifier, cancel_jobs)
    guard_holder.append(guard)

    tweaks, helper, captures = _build_control(fake, data, _sensor_window(hub))
    presets = PresetService(tweaks)
    games = GameWatcher(
        supervisor,
        profiles,
        lambda: _game_settings(settings),
        (lambda: set()) if fake else running_process_names,
        booster=GameBooster(presets),
        gpu_processes=(lambda: []) if fake else graphics_processes,
    )
    context = ApiContext(
        hub=hub,
        settings=settings,
        profiles=profiles,
        supervisor=supervisor,
        logs=logs,
        activity=activity,
        thermal=guard,
        fits=fits,
        importer=ProfileImporter(profiles, (lambda exclude: []) if fake else find_llama_servers),
        lab=lab,
        results=results,
        probe=probe,
        discovery=discovery,
        tuner=tuner,
        advisor=advisor,
        tweaks=tweaks,
        helper=helper,
        captures=captures,
        games=games,
        presets=presets,
        library=LibraryService(
            LibraryDeps(
                hub=FakeHub() if fake else HubClient(httpx.Client()),
                models_dir=lambda: _models_dir(settings, data, fake),
                totals_mb=lambda: _memory_totals(hub),
                create_profile=lambda path, name: _profile_for_download(profiles, path, name),
            )
        ),
        chat=ChatService(
            fake_chat.fake_stream if fake else partial(stream_chat, client),
            lambda: probe.current_url,
        ),
    )
    return create_app(context, token, port, static_dir=ui_dist_dir(), on_shutdown=[client.aclose])


def _build_supervisor(
    fake: bool,
    client: httpx.AsyncClient,
    probe: SwitchableServerProbe,
    logs: LogBuffer,
    fits: FitService,
    gpu: GpuSource,
    settings: SettingsStore,
    thermal_ok: Callable[[], bool],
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
        thermal_ok=thermal_ok,
    )
    holder.append(ServerSupervisor(deps))
    return holder[0]


def _build_lab(
    fake: bool, client: httpx.AsyncClient, gpu: GpuSource, results: ResultsStore
) -> BenchLab:
    if fake:
        bench_client = fake_server.FakeBenchClient()
        return BenchLab(
            BenchLabDeps(
                client_factory=lambda url: bench_client,
                server_info=fake_server.fake_server_info,
                gpu=gpu,
                fingerprint=lambda build, profile_hash: probe_environment(
                    build,
                    profile_hash,
                    gpu=lambda: ("fake", "0"),
                    ram=lambda: "0",
                    plan=lambda: "0",
                ),
                store=results,
            )
        )

    async def server_info(url: str) -> ServerInfo:
        http = LlamaHttp(url, client)
        if await http.health() is not ServerStatus.READY:
            return ServerInfo(ready=False, n_ctx=None, busy=0, build="")
        slots = await http.slots() or []
        props = await http.props() or {}
        return ServerInfo(
            ready=True,
            n_ctx=slots[0].n_ctx if slots else None,
            busy=sum(1 for slot in slots if slot.is_processing),
            build=str(props.get("build_info") or "unknown"),
        )

    return BenchLab(
        BenchLabDeps(
            client_factory=lambda url: CompletionClient(url, client),
            server_info=server_info,
            gpu=gpu,
            fingerprint=probe_environment,
            store=results,
        )
    )


def _build_discovery(fake: bool, client: httpx.AsyncClient, own_port: int) -> DiscoveryService:
    if fake:
        return DiscoveryService(
            scan_ports=lambda exclude: fake_server.FAKE_LISTENERS,
            probe=fake_server.fake_probe_port,
        )
    # منفذ الأداة نفسها لا يُفحص
    return DiscoveryService(
        scan_ports=listening_ports,
        probe=lambda port, process, pid: probe_port(client, port, process, pid),
        exclude_ports={own_port},
    )


def _read_machine_facts() -> MachineFacts:
    configured, part = read_ram_info()
    return MachineFacts(read_power_plan(), configured, part)


def _build_control(
    fake: bool, data: Path, sensor_window: SensorWindow
) -> tuple[TweakService, HelperService, CaptureService]:
    if fake:
        # سجل منفصل حتى لا تختلط تغييرات الوضع الوهمي بسجل الجهاز الحقيقي
        control = build_fake_control(
            data / "fake-changes.jsonl", data / "fake-captures", sensor_window
        )
        return control.tweaks, control.helper, control.captures
    channel = PipeClient(pipe_name(current_user_sid()))
    tweaks = TweakService(
        build_drivers(WinRegistry()), JournalStore(data / "changes.jsonl"), channel
    )
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    home = helper_home()
    helper = HelperService(
        HelperDeps(
            channel=channel,
            # مهمة قديمة تشير لمجلد المشروع لا تُعد مثبتة: تُعرض "تثبيت" فيُعاد تسجيلها محميةً
            task_exists=lambda: task_is_current(helper_pythonw(home)),
            run_task=run_task,
            request_install=lambda: request_elevated(pythonw, _PROJECT_ROOT, "--install"),
            request_uninstall=lambda: request_elevated(pythonw, _PROJECT_ROOT, "--uninstall"),
            on_ready=tweaks.reapply,
        )
    )
    # المساعد يكتب الالتقاطات في مجلده المحمي (قراءة فقط للمستخدم)؛ البيانات الوصفية تبقى عندنا
    captures_dir, tools_dir = home / "captures", data / "tools" / "presentmon"
    meta = SessionMetaStore(data / "captures")
    captures = CaptureService(
        channel,
        list_files=lambda: [path.name for path in captures_dir.glob("*.csv")],
        read_frames=lambda name: read_frame_times(captures_dir / name),
        capturing=is_capturing,
        tool_present=lambda: find_presentmon(tools_dir) is not None,
        sensor_window=sensor_window,
        load_meta=meta.load,
        save_meta=meta.save,
    )
    return tweaks, helper, captures


def _game_settings(settings: SettingsStore) -> GameSettings:
    current = settings.load()
    return GameSettings(current.games, current.free_vram_for_games, current.boost_games)


def _sensor_window(hub: TelemetryHub) -> SensorWindow:
    """عينات المراقبة داخل نافذة الالتقاط؛ التاريخ المحفوظ يغطي آخر 15 دقيقة."""

    def window(start: float, end: float) -> SensorSummary | None:
        return summarize([s for s in hub.history(_HISTORY_S) if start <= s.t <= end])

    return window


def _models_dir(settings: SettingsStore, data: Path, fake: bool) -> Path:
    if fake:
        return data / "fake-models"
    chosen = settings.load().models_dir
    return Path(chosen) if chosen else Path.home() / "LLMModels"


def _memory_totals(hub: TelemetryHub) -> tuple[int, int]:
    latest = hub.latest()
    vram = latest.gpu.vram_total_mb if latest and latest.gpu else 0
    return vram, psutil.virtual_memory().total // 2**20


def _profile_for_download(profiles: ProfileStore, path: Path, name: str) -> str | None:
    """ملف إعدادات للنموذج المنزّل بنفس llama-server المستخدم في آخر ملف معروف."""
    known = profiles.list_latest()
    if not known:
        return None
    argv = [str(known[-1].binary), "-m", str(path), "--port", "8090", "-c", "8192", "--metrics"]
    return profiles.save_new_version(parse_command(argv, profile_id_for(name))).id
