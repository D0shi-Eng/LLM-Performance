"""كل ما تحتاجه طبقة الـAPI من الخدمات، مُجمّعًا في مكان واحد يبنيه جذر التركيب."""

from __future__ import annotations

from dataclasses import dataclass

from llmperf.adapters.profile_store import ProfileStore
from llmperf.adapters.results_store import ResultsStore
from llmperf.adapters.settings_store import SettingsStore
from llmperf.adapters.switchable_probe import SwitchableServerProbe
from llmperf.services.advisor_service import AdvisorService
from llmperf.services.bench_lab import BenchLab
from llmperf.services.capture_service import CaptureService
from llmperf.services.chat_service import ChatService
from llmperf.services.discovery_service import DiscoveryService
from llmperf.services.fit_service import FitService
from llmperf.services.game_watcher import GameWatcher
from llmperf.services.helper_service import HelperService
from llmperf.services.library_service import LibraryService
from llmperf.services.log_buffer import LogBuffer
from llmperf.services.preset_service import PresetService
from llmperf.services.profile_importer import ProfileImporter
from llmperf.services.server_supervisor import ServerSupervisor
from llmperf.services.telemetry_hub import TelemetryHub
from llmperf.services.thermal_guard import ThermalGuard
from llmperf.services.tuner import Tuner
from llmperf.services.tweak_service import TweakService


@dataclass(frozen=True)
class ApiContext:
    hub: TelemetryHub
    settings: SettingsStore
    profiles: ProfileStore
    supervisor: ServerSupervisor
    logs: LogBuffer
    activity: LogBuffer
    thermal: ThermalGuard
    fits: FitService
    importer: ProfileImporter
    lab: BenchLab
    results: ResultsStore
    probe: SwitchableServerProbe
    discovery: DiscoveryService
    tuner: Tuner
    advisor: AdvisorService
    tweaks: TweakService
    helper: HelperService
    captures: CaptureService
    games: GameWatcher
    presets: PresetService
    chat: ChatService
    library: LibraryService
