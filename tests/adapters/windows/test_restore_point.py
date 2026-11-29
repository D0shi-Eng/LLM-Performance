import subprocess

import pytest

from llmperf.adapters.windows.restore_point import create_restore_point
from llmperf.adapters.windows.system_tools import powershell_exe


def runner(stdout="", code=0, raises=None):
    def run(argv):
        # مسار مطلق من System32: لا يُحل الاسم من مجلد العمل أو PATH
        assert argv[0] == powershell_exe()
        if raises:
            raise raises
        return subprocess.CompletedProcess(argv, code, stdout=stdout, stderr="")

    return run


@pytest.mark.parametrize(
    ("run", "outcome"),
    [
        (runner("CREATED\n"), "created"),
        (runner("WARNING...\nRECENT\n"), "recent"),
        (runner("", code=1), "failed"),
        (runner("garbage"), "failed"),
        (runner(raises=OSError("no powershell")), "failed"),
    ],
)
def test_outcomes(run, outcome):
    assert create_restore_point(run) == outcome
