import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from llmperf.adapters.helper.task import request_elevated, task_xml

NS = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}


def parsed():
    xml = task_xml("S-1-5-21-7", Path(r"C:\proj\.venv\Scripts\pythonw.exe"), Path(r"C:\proj"))
    return ET.fromstring(xml.split("?>", 1)[1])


def test_task_runs_with_highest_privileges_for_the_user_only():
    root = parsed()
    assert root.find(".//t:RunLevel", NS).text == "HighestAvailable"
    assert root.find(".//t:UserId", NS).text == "S-1-5-21-7"
    assert root.find(".//t:LogonType", NS).text == "InteractiveToken"


def test_user_may_run_but_not_modify_the_task():
    sddl = parsed().find(".//t:SecurityDescriptor", NS).text
    assert "(A;;GRGX;;;S-1-5-21-7)" in sddl
    assert "GA;;;S-1-5-21-7" not in sddl


def test_action_is_the_fixed_serve_command():
    root = parsed()
    assert root.find(".//t:Command", NS).text.endswith("pythonw.exe")
    # -I: لا مجلد عمل ولا متغيرات PYTHON* ولا site المستخدم في مسار الاستيراد
    assert root.find(".//t:Arguments", NS).text == "-I -B -m llmperf.helper --serve"
    assert root.find(".//t:ExecutionTimeLimit", NS).text == "PT0S"


def test_paths_are_xml_escaped():
    xml = task_xml("S-1", Path(r"C:\a&b\pythonw.exe"), Path(r"C:\a&b"))
    assert "a&amp;b" in xml and "a&b\\" not in xml


def test_elevation_only_for_known_flags():
    with pytest.raises(ValueError):
        request_elevated(Path("p.exe"), Path("."), "--anything")
