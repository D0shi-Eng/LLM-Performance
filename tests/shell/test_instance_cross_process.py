import subprocess
import sys
import textwrap

from llmperf.shell.instance import acquire_single_instance

_HOLDER = textwrap.dedent(
    """
    import sys, time
    from pathlib import Path
    from llmperf.shell.instance import acquire_single_instance
    lock = acquire_single_instance(Path(sys.argv[1]))
    print("held" if lock else "busy", flush=True)
    time.sleep(30)
    """
)


def test_lock_is_exclusive_across_processes(tmp_path):
    lock_path = tmp_path / "app.lock"
    holder = subprocess.Popen(
        [sys.executable, "-c", _HOLDER, str(lock_path)], stdout=subprocess.PIPE, text=True
    )
    try:
        assert holder.stdout.readline().strip() == "held"
        assert acquire_single_instance(lock_path) is None
    finally:
        holder.kill()
        holder.wait()
        holder.stdout.close()
