"""PresentMon من Intel: التقاط أزمنة الإطار لبرنامج واحد لمدة محددة، وقراءة ملف CSV الناتج.

الالتقاط يحتاج صلاحيات مدير (ETW) فيُنفَّذ داخل المساعد. قبل كل تشغيل نتحقق أن الملف
موقّع من Intel. مجلد الأدوات يكتبه المستخدم، لذلك يُنسخ الملف أولًا لمجلد محمي لا يكتبه
إلا المدير، ثم تُفحص النسخة وتُشغَّل هي؛ فلا يمكن تبديل الملف بين الفحص والتشغيل.
"""

from __future__ import annotations

import csv
import shutil
import subprocess
import time
from collections.abc import Callable, Sequence
from pathlib import Path

import psutil

from llmperf.adapters.windows.system_tools import powershell_argv, powershell_env
from llmperf.domain.tweaks import TweakError

SESSION_NAME = "LLMPerfCapture"
TRUSTED_SIGNER = "CN=Intel Corporation"
_FRAME_COLUMNS = ("msbetweenpresents", "frametime")
_PATTERN = "PresentMon-*-x64.exe"
# المسار يمر عبر متغير بيئة لا داخل نص الأمر، فلا مجال لحقن أوامر في PowerShell
_SIGNATURE_SCRIPT = (
    "$s = Get-AuthenticodeSignature -LiteralPath $env:LLMPERF_SIGNED_FILE; "
    '"$($s.Status)|$($s.SignerCertificate.Subject)"'
)

Runner = Callable[[Sequence[str], dict[str, str]], str]


def find_presentmon(tools_dir: Path) -> Path | None:
    candidates = sorted(tools_dir.glob(_PATTERN))
    return candidates[-1] if candidates else None


def capture_argv(exe: Path, process: str, seconds: int, output: Path) -> list[str]:
    return [
        str(exe),
        "--process_name",
        process,
        "--output_file",
        str(output),
        "--timed",
        str(seconds),
        "--terminate_after_timed",
        "--no_console_stats",
        "--v1_metrics",
        "--session_name",
        SESSION_NAME,
        "--stop_existing_session",
    ]


def read_frame_times(path: Path) -> list[float]:
    """أزمنة الإطار بالميلي ثانية؛ أي سطر غير رقمي يُتجاهل."""
    with path.open(encoding="utf-8", errors="replace", newline="") as handle:
        reader = csv.reader(handle)
        header = [name.strip().lower() for name in next(reader, [])]
        column = next((header.index(c) for c in _FRAME_COLUMNS if c in header), None)
        if column is None:
            return []
        times: list[float] = []
        for row in reader:
            try:
                times.append(float(row[column]))
            except (IndexError, ValueError):
                continue
        return times


def is_capturing() -> bool:
    return any(
        (proc.info.get("name") or "").lower().startswith("presentmon")
        for proc in psutil.process_iter(["name"])
    )


def _run_powershell(argv: Sequence[str], env: dict[str, str]) -> str:
    result = subprocess.run(
        list(argv),
        capture_output=True,
        text=True,
        timeout=30,
        env=env,
        creationflags=subprocess.CREATE_NO_WINDOW,
        check=False,
    )
    return result.stdout.strip()


def is_signed_by_intel(exe: Path, run: Runner = _run_powershell) -> bool:
    env = powershell_env({"LLMPERF_SIGNED_FILE": str(exe)})
    command = powershell_argv(_SIGNATURE_SCRIPT)
    try:
        status, _, subject = run(command, env).partition("|")
    except (OSError, subprocess.TimeoutExpired):
        return False
    return status == "Valid" and subject.startswith(TRUSTED_SIGNER)


class FrameCapturer:
    """يبدأ التقاطًا في الخلفية ويرجع اسم الملف فورًا؛ PresentMon ينهي نفسه بعد المدة."""

    def __init__(
        self,
        tools_dir: Path,
        captures_dir: Path,
        verify: Callable[[Path], bool] = is_signed_by_intel,
        launch: Callable[[list[str]], object] | None = None,
        clock: Callable[[], float] = time.time,
        protected_tools: Path | None = None,
    ) -> None:
        self._tools_dir = tools_dir
        self._protected_tools = protected_tools
        self._captures_dir = captures_dir
        self._verify = verify
        self._launch = launch or _launch_detached
        self._clock = clock

    def start(self, process: str, seconds: int) -> str:
        source = find_presentmon(self._tools_dir)
        if source is None:
            raise TweakError("capture.unavailable")
        exe = self._stage(source)
        if not self._verify(exe):
            if exe != source:
                exe.unlink(missing_ok=True)
            raise TweakError("capture.untrusted")
        self._captures_dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(self._clock()))
        name = f"{stamp}_{process}.csv"
        try:
            self._launch(capture_argv(exe, process, seconds, self._captures_dir / name))
        except OSError as exc:
            raise TweakError("capture.failed", reason=str(exc)) from exc
        return name

    def _stage(self, source: Path) -> Path:
        """نسخة في المجلد المحمي (إن وُجد) حتى لا يتغير الملف بعد فحص توقيعه."""
        if self._protected_tools is None:
            return source
        self._protected_tools.mkdir(parents=True, exist_ok=True)
        target = self._protected_tools / source.name
        try:
            shutil.copyfile(source, target)
        except OSError as exc:
            raise TweakError("capture.failed", reason=str(exc)) from exc
        return target


def _launch_detached(argv: list[str]) -> object:
    return subprocess.Popen(
        argv,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
