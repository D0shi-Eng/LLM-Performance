"""سياق API كامل بتبعيات وهمية: لا عمليات حقيقية ولا كرت شاشة."""

import pytest
from fastapi.testclient import TestClient

from llmperf.adapters.discovery import ListeningPort
from llmperf.adapters.process_scan import RunningServer
from llmperf.adapters.profile_store import ProfileStore
from llmperf.adapters.results_store import ResultsStore
from llmperf.adapters.settings_store import SettingsStore
from llmperf.adapters.switchable_probe import SwitchableServerProbe
from llmperf.api.app import create_app
from llmperf.api.context import ApiContext
from llmperf.dev.fake_chat import fake_stream
from llmperf.dev.fake_control import build_fake_control
from llmperf.dev.fake_hub import FakeHub
from llmperf.domain.advisor import BALANCED_PLAN
from llmperf.domain.profile import parse_command
from llmperf.services.advisor_service import AdvisorService, MachineFacts
from llmperf.services.bench_lab import BenchLab, BenchLabDeps, ServerInfo
from llmperf.services.chat_service import ChatService
from llmperf.services.discovery_service import DiscoveryService
from llmperf.services.fit_service import FitService
from llmperf.services.game_booster import GameBooster
from llmperf.services.game_watcher import GameSettings, GameWatcher
from llmperf.services.library_service import LibraryDeps, LibraryService
from llmperf.services.log_buffer import LogBuffer
from llmperf.services.preset_service import PresetService
from llmperf.services.profile_importer import ProfileImporter
from llmperf.services.thermal_guard import ThermalGuard
from llmperf.services.tuner import Tuner, TunerDeps
from tests.domain.test_vram import HYBRID_META
from tests.services.test_bench_lab import FP, FakeClient, FakeGpu
from tests.services.test_server_supervisor import World
from tests.services.test_telemetry_hub import make_hub

TOKEN = "test-token"
PORT = 8765
HOST = f"127.0.0.1:{PORT}"
HEADERS = {"X-LLMPerf-Token": TOKEN, "Host": HOST}


class NullNotifier:
    def notify(self, key, **params):
        pass


class Env:
    def __init__(self, tmp_path):
        self.model = tmp_path / "model.gguf"
        self.model.write_bytes(b"GGUF" + b"\0" * 1024)
        self.world = World()
        self.control = build_fake_control(tmp_path / "changes.jsonl", tmp_path / "captures")
        self.processes: set[str] = set()
        self.gpu_processes: list = []
        self.clock = [0.0]
        self.hub = make_hub(self.clock)
        self.settings = SettingsStore(tmp_path / "settings.json")
        self.profiles = ProfileStore(tmp_path / "profiles")
        self.running: list[RunningServer] = []
        self.discovered = []
        self.activity = LogBuffer()
        self.plan = BALANCED_PLAN
        self.power_switches: list[str] = []
        supervisor = self.world.supervisor()
        self.bench_info = ServerInfo(ready=True, n_ctx=16384, busy=0, build="b10683")
        self.results = ResultsStore(tmp_path / "results.db")
        self.lab = BenchLab(
            BenchLabDeps(
                client_factory=lambda url: FakeClient(),
                server_info=self._bench_info,
                gpu=FakeGpu([40]),
                fingerprint=lambda build, profile_hash: FP,
                store=self.results,
            )
        )
        fits = FitService(read_metadata=lambda path: HYBRID_META, gpu_totals=lambda: (16311, 300))
        self.tuner = Tuner(
            TunerDeps(supervisor, self.lab, fits.evaluate, FakeGpu([40]), self.profiles)
        )
        self.context = ApiContext(
            hub=self.hub,
            settings=self.settings,
            profiles=self.profiles,
            supervisor=supervisor,
            logs=self.world.logs,
            activity=self.activity,
            thermal=ThermalGuard(lambda: (75, 80), supervisor, NullNotifier(), _no_jobs),
            fits=FitService(
                read_metadata=lambda path: HYBRID_META, gpu_totals=lambda: (16311, 300)
            ),
            importer=ProfileImporter(self.profiles, lambda exclude: list(self.running)),
            lab=self.lab,
            results=self.results,
            probe=SwitchableServerProbe(lambda url, own: None, "http://127.0.0.1:8080"),
            discovery=DiscoveryService(
                lambda exclude: [ListeningPort(s.port, s.pid, s.process) for s in self.discovered],
                self._probe_port,
            ),
            tuner=self.tuner,
            advisor=AdvisorService(
                latest=self.hub.latest,
                discovered=lambda: [],
                watched=lambda: "http://127.0.0.1:8080",
                read_facts=lambda: MachineFacts(self.plan, 4800, "AX5U6000C3616G-DTLAB"),
                set_power_plan=self._switch_plan,
            ),
            tweaks=self.control.tweaks,
            helper=self.control.helper,
            captures=self.control.captures,
            presets=PresetService(self.control.tweaks),
            chat=ChatService(fake_stream, lambda: "http://127.0.0.1:8080"),
            library=LibraryService(
                LibraryDeps(
                    FakeHub(),
                    lambda: tmp_path / "models",
                    lambda: (16311, 31900),
                    lambda path, name: "model-q4-k-m",
                )
            ),
            games=GameWatcher(
                supervisor,
                self.profiles,
                lambda: GameSettings(
                    self.settings.load().games,
                    self.settings.load().free_vram_for_games,
                    self.settings.load().boost_games,
                ),
                lambda: self.processes,
                booster=GameBooster(PresetService(self.control.tweaks)),
                gpu_processes=lambda: self.gpu_processes,
            ),
        )
        self.app = create_app(self.context, TOKEN, PORT, static_dir=None, run_background=False)
        self.client = TestClient(self.app, base_url=f"http://{HOST}")

    def _switch_plan(self, guid):
        self.power_switches.append(guid)
        self.plan = guid
        return True

    async def _probe_port(self, port, process, pid):
        return next((s for s in self.discovered if s.port == port), None)

    async def _bench_info(self, url):
        return self.bench_info

    def seed_profile(self, profile_id="bonsai2-27b"):
        argv = ["llama-server.exe", "-m", str(self.model), "--port", "8090", "-c", "16384"]
        return self.profiles.save_new_version(parse_command(argv, profile_id))


async def _no_jobs():
    pass


@pytest.fixture
def env(tmp_path):
    return Env(tmp_path)
