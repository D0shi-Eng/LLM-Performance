from llmperf.dev.fake_helper import FakeHelperControl, InProcessHelper
from llmperf.services.helper_service import HelperDeps, HelperService


async def no_sleep(seconds):
    return None


def make():
    helper = InProcessHelper({})
    control = FakeHelperControl(helper)
    ready = []
    service = HelperService(
        HelperDeps(
            channel=helper,
            task_exists=control.task_exists,
            run_task=control.run_task,
            request_install=control.request_install,
            request_uninstall=control.request_uninstall,
            on_ready=lambda: ready.append(True),
        ),
        sleep=no_sleep,
    )
    return service, control, ready


async def test_not_installed_means_not_running_and_no_start():
    service, _, ready = make()
    assert await service.ensure_running() is False
    assert ready == []
    assert (service.status().installed, service.status().running) == (False, False)


async def test_installed_helper_is_started_and_ready_fires_once():
    service, control, ready = make()
    control.request_install()
    assert await service.ensure_running() is True
    assert await service.ensure_running() is True
    assert ready == [True]


async def test_ready_fires_again_after_helper_restarts():
    service, control, ready = make()
    control.request_install()
    await service.ensure_running()
    control.request_uninstall()
    assert await service.ensure_running() is False
    control.request_install()
    await service.ensure_running()
    assert ready == [True, True]
