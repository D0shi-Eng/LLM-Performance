from dataclasses import dataclass

from llmperf.domain.profile import ProfileError
from llmperf.services.game_watcher import GameSettings, GameWatcher
from llmperf.services.server_supervisor import StartRefused, SupervisorSnapshot, SupervisorState


@dataclass
class Profile:
    id: str
    version: int


class FakeSupervisor:
    def __init__(self, running=True):
        self.current = SupervisorSnapshot(SupervisorState.READY, "bonsai", 3) if running else None
        self.calls = []
        self.refuse = None

    def snapshot(self):
        return self.current or SupervisorSnapshot(SupervisorState.STOPPED)

    async def stop(self):
        self.calls.append("stop")
        self.current = None

    async def start(self, profile):
        self.calls.append(("start", profile.id, profile.version))
        if self.refuse:
            raise self.refuse
        self.current = SupervisorSnapshot(SupervisorState.READY, profile.id, profile.version)


class FakeProfiles:
    def __init__(self, missing=False):
        self.missing = missing

    def get(self, profile_id, version=None):
        if self.missing:
            raise ProfileError("profile.not_found")
        return Profile(profile_id, version)


def make(running=True, free_vram=True, missing=False):
    names = {"explorer.exe"}
    supervisor = FakeSupervisor(running)
    watcher = GameWatcher(
        supervisor,
        FakeProfiles(missing),
        lambda: GameSettings(("cs2.exe",), free_vram),
        lambda: names,
    )
    return watcher, supervisor, names


async def test_game_start_frees_vram_and_exit_restores_same_version():
    watcher, supervisor, names = make()
    names.add("cs2.exe")
    await watcher.tick()
    assert supervisor.calls == ["stop"]
    assert watcher.status().freed_profile == "bonsai"
    await watcher.tick()
    assert supervisor.calls == ["stop"]
    names.discard("cs2.exe")
    await watcher.tick()
    assert supervisor.calls == ["stop", ("start", "bonsai", 3)]
    assert watcher.status().freed_profile is None


async def test_nothing_happens_when_feature_is_off():
    watcher, supervisor, names = make(free_vram=False)
    names.add("cs2.exe")
    await watcher.tick()
    assert supervisor.calls == []
    assert watcher.status().game == "cs2.exe"


async def test_no_managed_model_means_nothing_to_free():
    watcher, supervisor, names = make(running=False)
    names.add("cs2.exe")
    await watcher.tick()
    assert supervisor.calls == []


async def test_failed_reload_is_logged_not_raised():
    watcher, supervisor, names = make()
    names.add("cs2.exe")
    await watcher.tick()
    supervisor.refuse = StartRefused("vram.insufficient")
    names.discard("cs2.exe")
    await watcher.tick()
    assert watcher.status().freed_profile is None


async def test_deleted_profile_does_not_break_the_watcher():
    watcher, _, names = make(missing=True)
    names.add("cs2.exe")
    await watcher.tick()
    names.discard("cs2.exe")
    await watcher.tick()
    assert watcher.status().freed_profile is None
