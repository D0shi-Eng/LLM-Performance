"""بصمة البيئة: كل ما قد يغيّر نتيجة القياس دون أن يكون هو المتغير المقصود."""

from __future__ import annotations

import logging
import re
import subprocess
from collections.abc import Callable

import pynvml

from llmperf.adapters.windows.system_tools import powershell_argv, powershell_env, tool
from llmperf.domain.bench import EnvFingerprint

_log = logging.getLogger(__name__)
_UNKNOWN = "unknown"
_GUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.IGNORECASE)
_TIMEOUT_S = 10


def parse_power_plan(text: str) -> str:
    match = _GUID.search(text)
    return match.group(0).lower() if match else _UNKNOWN


def read_gpu_identity() -> tuple[str, str]:
    pynvml.nvmlInit()
    try:
        handle = pynvml.nvmlDeviceGetHandleByIndex(0)
        return _text(pynvml.nvmlDeviceGetName(handle)), _text(pynvml.nvmlSystemGetDriverVersion())
    finally:
        pynvml.nvmlShutdown()


def read_ram_speed() -> str:
    """سرعة الرام المهيأة فعليًا (تكشف تفعيل XMP أو عدمه)."""
    command = "(Get-CimInstance Win32_PhysicalMemory | Select-Object -First 1).ConfiguredClockSpeed"
    return _powershell(command) or _UNKNOWN


def read_power_plan() -> str:
    return parse_power_plan(_run([tool("powercfg"), "/getactivescheme"]))


def probe_environment(
    build: str,
    profile_hash: str,
    gpu: Callable[[], tuple[str, str]] = read_gpu_identity,
    ram: Callable[[], str] = read_ram_speed,
    plan: Callable[[], str] = read_power_plan,
) -> EnvFingerprint:
    gpu_name, driver = _safe(gpu, (_UNKNOWN, _UNKNOWN))
    return EnvFingerprint(
        gpu_name=gpu_name,
        driver=driver,
        build=build,
        profile_hash=profile_hash,
        ram_mhz=_safe(ram, _UNKNOWN),
        power_plan=_safe(plan, _UNKNOWN),
    )


def _safe[T](reader: Callable[[], T], fallback: T) -> T:
    # قراءة فاشلة تصبح "unknown" فتظهر في عدم التطابق بدل إيقاف القياس
    try:
        return reader()
    except Exception as exc:
        _log.warning("Environment reader failed: %s", exc)
        return fallback


def _powershell(command: str) -> str:
    return _run(powershell_argv(command), powershell_env()).strip()


def _run(argv: list[str], env: dict[str, str] | None = None) -> str:
    completed = subprocess.run(
        argv,
        env=env,
        capture_output=True,
        text=True,
        timeout=_TIMEOUT_S,
        creationflags=subprocess.CREATE_NO_WINDOW,
        check=False,
    )
    return completed.stdout


def _text(value: str | bytes) -> str:
    return value.decode() if isinstance(value, bytes) else value


def read_ram_info() -> tuple[int | None, str]:
    """(السرعة المهيأة فعليًا، رقم القطعة) لأول شريحة رام؛ رقم القطعة يكشف السرعة المقننة."""
    command = (
        "$m = Get-CimInstance Win32_PhysicalMemory | Select-Object -First 1; "
        '"$($m.ConfiguredClockSpeed)|$($m.PartNumber)"'
    )
    speed, _, part = _powershell(command).partition("|")
    return (int(speed) if speed.strip().isdigit() else None), part.strip()


def set_power_plan(guid: str) -> bool:
    """تبديل خطة الطاقة (لا يحتاج صلاحيات مدير) ثم التحقق من أنها صارت فعالة."""
    _run([tool("powercfg"), "/setactive", guid])
    return read_power_plan() == guid
