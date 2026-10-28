"""جذر التركيب: المكان الوحيد الذي يربط المحوّلات الحقيقية أو الوهمية بالخدمات."""

from __future__ import annotations

import time

import httpx
from fastapi import FastAPI

from llmperf.adapters.host_metrics import PsutilHost
from llmperf.adapters.llama_http import LlamaHttp
from llmperf.adapters.llama_probe import LlamaServerProbe
from llmperf.adapters.nvml_gpu import NvmlGpu
from llmperf.adapters.settings_store import SettingsStore
from llmperf.api.app import create_app
from llmperf.dev.fake_sources import FakeGpuSource, FakeHostSource, FakeServerProbe
from llmperf.domain.ports import GpuSource, HostSource, ServerProbe
from llmperf.domain.rate import GenerationRateTracker
from llmperf.domain.telemetry import Ownership
from llmperf.services.telemetry_hub import TelemetryHub
from llmperf.shell.paths import app_data_dir, ui_dist_dir

# الخادم الحالي على هذا الجهاز؛ في M1 يُراقب فقط ولا تُرسل له إلا طلبات GET
EXTERNAL_SERVER_URL = "http://127.0.0.1:8080"


def build_sources(fake: bool) -> tuple[GpuSource, HostSource, ServerProbe]:
    if fake:
        return FakeGpuSource(), FakeHostSource(), FakeServerProbe()
    http = LlamaHttp(EXTERNAL_SERVER_URL, httpx.AsyncClient())
    probe = LlamaServerProbe(
        http, EXTERNAL_SERVER_URL, Ownership.EXTERNAL, GenerationRateTracker(), now=time.time
    )
    return NvmlGpu(), PsutilHost(), probe


def build_app(fake: bool, token: str, port: int) -> FastAPI:
    gpu, host, server = build_sources(fake)
    hub = TelemetryHub(gpu, host, server, now=time.time)
    settings = SettingsStore(app_data_dir() / "settings.json")
    return create_app(hub, settings, token, port, static_dir=ui_dist_dir())
