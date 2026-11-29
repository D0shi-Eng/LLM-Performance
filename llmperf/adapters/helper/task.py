"""تسجيل المساعد كمهمة مجدولة بأعلى صلاحيات، وتشغيلها لاحقًا بلا نافذة UAC.

التسجيل وحده يحتاج مديرًا (مرة واحدة بموافقة المستخدم)؛ واصف أمان المهمة يمنح
المستخدم القراءة والتشغيل فقط، فلا يستطيع برنامج بصلاحياته العادية تعديل أمرها.
"""

from __future__ import annotations

import ctypes
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Callable, Sequence
from pathlib import Path
from xml.sax.saxutils import escape

from llmperf.adapters.windows.system_tools import tool

TASK_NAME = r"LLMPerf\Helper"
_NS = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
_SW_HIDE = 0
# ShellExecute يرجع قيمة أكبر من 32 عند النجاح
_SHELL_OK = 32


def task_xml(user_sid: str, pythonw: Path, workdir: Path) -> str:
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.4" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>LLM Performance Studio elevated helper (closed command list)</Description>
    <SecurityDescriptor>D:(A;;GA;;;SY)(A;;GA;;;BA)(A;;GRGX;;;{escape(user_sid)})</SecurityDescriptor>
  </RegistrationInfo>
  <Principals>
    <Principal id="Author">
      <UserId>{escape(user_sid)}</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>HighestAvailable</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Hidden>true</Hidden>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{escape(str(pythonw))}</Command>
      <Arguments>-I -B -m llmperf.helper --serve</Arguments>
      <WorkingDirectory>{escape(str(workdir))}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


def _schtasks(args: Sequence[str]) -> int:
    result = subprocess.run(
        [tool("schtasks"), *args],
        capture_output=True,
        timeout=30,
        creationflags=subprocess.CREATE_NO_WINDOW,
        check=False,
    )
    return result.returncode


def register_task(xml: str) -> bool:
    """يُستدعى من عملية مرفوعة فقط (--install)."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "helper-task.xml"
        path.write_text(xml, encoding="utf-16")
        return _schtasks(["/Create", "/TN", TASK_NAME, "/XML", str(path), "/F"]) == 0


def delete_task() -> bool:
    return _schtasks(["/Delete", "/TN", TASK_NAME, "/F"]) == 0


def query_task_xml() -> str | None:
    result = subprocess.run(
        [tool("schtasks"), "/Query", "/TN", TASK_NAME, "/XML"],
        capture_output=True,
        text=True,
        timeout=30,
        creationflags=subprocess.CREATE_NO_WINDOW,
        check=False,
    )
    return result.stdout if result.returncode == 0 else None


def parse_task_command(xml: str) -> str | None:
    # schtasks يعلن UTF-16 في الترويسة بينما النص مفكوك أصلًا؛ نحذفها قبل التحليل
    body = xml.split("?>", 1)[1] if xml.lstrip().startswith("<?xml") else xml
    try:
        node = ET.fromstring(body).find(".//t:Actions/t:Exec/t:Command", _NS)
    except ET.ParseError:
        return None
    return node.text.strip() if node is not None and node.text else None


def task_is_current(expected: Path, query: Callable[[], str | None] = query_task_xml) -> bool:
    """المهمة مثبتة وتشير للمفسّر المحمي؛ مهمة قديمة تشير لمجلد المشروع لا تُعد مثبتة."""
    xml = query()
    command = parse_task_command(xml) if xml else None
    return command is not None and command.lower() == str(expected).lower()


def run_task() -> bool:
    return _schtasks(["/Run", "/TN", TASK_NAME]) == 0


def request_elevated(pythonw: Path, workdir: Path, flag: str) -> bool:
    """يطلب من ويندوز نافذة UAC؛ المستخدم وحده يقرر. False عند الرفض أو الفشل."""
    if flag not in ("--install", "--uninstall"):
        raise ValueError(flag)
    result = ctypes.windll.shell32.ShellExecuteW(
        None, "runas", str(pythonw), f"-m llmperf.helper {flag}", str(workdir), _SW_HIDE
    )
    return int(result) > _SHELL_OK
