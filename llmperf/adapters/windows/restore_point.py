"""نقطة استعادة للنظام قبل التغييرات الكبيرة (تحتاج صلاحيات مدير).

ويندوز يرفض افتراضيًا أكثر من نقطة كل 24 ساعة؛ نميّز هذه الحالة عن الفشل الحقيقي.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable, Sequence
from typing import Literal

from llmperf.adapters.windows.system_tools import powershell_argv, powershell_env

Outcome = Literal["created", "recent", "failed"]

# وصف ثابت: لا يمر أي نص من المستخدم إلى PowerShell
_SCRIPT = (
    "$w = $null; "
    "Checkpoint-Computer -Description 'LLM Performance Studio' "
    "-RestorePointType MODIFY_SETTINGS -WarningVariable w -ErrorAction Stop; "
    "if ($w) { 'RECENT' } else { 'CREATED' }"
)
_COMMAND = powershell_argv(_SCRIPT)


def _run(argv: Sequence[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(argv),
        capture_output=True,
        text=True,
        timeout=180,
        env=powershell_env(),
        creationflags=subprocess.CREATE_NO_WINDOW,
        check=False,
    )


def create_restore_point(
    run: Callable[[Sequence[str]], subprocess.CompletedProcess[str]] = _run,
) -> Outcome:
    try:
        result = run(_COMMAND)
    except (OSError, subprocess.TimeoutExpired):
        return "failed"
    output = result.stdout.strip().splitlines()
    marker = output[-1] if output else ""
    if result.returncode != 0 or marker not in ("CREATED", "RECENT"):
        return "failed"
    return "created" if marker == "CREATED" else "recent"
