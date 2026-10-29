"""منافذ القراءة: العقود التي تنفّذها المحوّلات وتستهلكها الخدمات."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Literal, Protocol, runtime_checkable

from llmperf.domain.changes import Change
from llmperf.domain.helper_protocol import HelperRequest, HelperResponse
from llmperf.domain.profile import ModelProfile
from llmperf.domain.telemetry import GpuReading, HostReading, Ownership, ServerReading
from llmperf.domain.tweaks import TweakValue


class GpuSource(Protocol):
    def read(self) -> GpuReading | None:
        """قراءة فورية؛ None تعني أن كرت الشاشة غير متاح الآن."""
        ...


class HostSource(Protocol):
    def read(self) -> HostReading: ...


class ServerProbe(Protocol):
    async def read(self) -> ServerReading: ...


class ManagedProcess(Protocol):
    """عملية خادم شغّلتها الأداة."""

    @property
    def pid(self) -> int: ...

    def poll(self) -> int | None: ...

    def terminate_and_wait(self, timeout_s: float) -> int | None: ...


class ProcessLauncher(Protocol):
    def launch(self, argv: Sequence[str], log_sink: Callable[[str], None]) -> ManagedProcess: ...


class ProbeTarget(Protocol):
    """توجيه المراقبة إلى الخادم المملوك ثم إعادتها للخارجي."""

    def target(self, url: str, ownership: Ownership) -> None: ...

    def reset(self) -> None: ...


class ProfileRepository(Protocol):
    """مخزن ملفات الإعدادات كما تراه الخدمات؛ التنفيذ في adapters/profile_store."""

    def get(self, profile_id: str, version: int | None = None) -> ModelProfile: ...

    def save_new_version(self, profile: ModelProfile) -> ModelProfile: ...


Hive = Literal["HKCU", "HKLM"]


class Registry(Protocol):
    """سجل ويندوز كما تحتاجه المشغّلات؛ int يُكتب DWORD و str نصًا و bytes ثنائيًا."""

    def read(self, hive: Hive, path: str, name: str) -> object | None: ...

    def write(self, hive: Hive, path: str, name: str, value: int | str | bytes) -> None: ...

    def delete(self, hive: Hive, path: str, name: str) -> None:
        """حذف قيمة غير موجودة ليس خطأ."""
        ...

    def values(self, hive: Hive, path: str) -> dict[str, object]: ...

    def subkeys(self, hive: Hive, path: str) -> list[str]: ...


class TweakDriver(Protocol):
    """قراءة وكتابة إعداد واحد من الكتالوج على النظام الفعلي."""

    def read(self, target: str) -> TweakValue: ...

    def write(self, target: str, value: TweakValue) -> None: ...


@runtime_checkable
class EnumerableDriver(Protocol):
    """مشغّل له أهداف متعددة (عناصر بدء التشغيل، قواعد الأولوية)."""

    def targets(self) -> list[str]: ...


@runtime_checkable
class BoundedDriver(Protocol):
    """مشغّل حدوده الفعلية من العتاد: (أدنى، أعلى، افتراضي)."""

    def bounds(self) -> tuple[int, int, int] | None: ...


class ChangeJournal(Protocol):
    def append(
        self,
        tweak: str,
        target: str,
        before: TweakValue,
        after: TweakValue,
        status: str,
        error: str | None = None,
        batch: str | None = None,
    ) -> Change: ...

    def mark_reverted(self, change_id: int) -> None: ...

    def all(self) -> list[Change]: ...


class HelperChannel(Protocol):
    """قناة المساعد بصلاحيات المدير؛ لا ترفع استثناءات بل ترجع ردًا برمز الفشل."""

    def call(self, request: HelperRequest) -> HelperResponse: ...
