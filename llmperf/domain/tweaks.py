"""كتالوج إعدادات ويندوز والكرت القابلة للتحكم، والتحقق من قيمها وأهدافها.

هذا الملف هو "القائمة المغلقة": المساعد بصلاحيات المدير لا ينفّذ إلا ما يمر من هنا،
لذلك كل قيمة وكل هدف يُتحقق منهما بصرامة قبل أن يصل أي شيء للنظام.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from llmperf.domain.games import EXE_NAME

# None تعني "غير موجود": قيمة سجل محذوفة أو قاعدة غير مضبوطة؛ تُستخدم عند الاسترجاع فقط
TweakValue = bool | int | str | None
Kind = Literal["toggle", "choice", "range"]
Category = Literal["power", "gpu", "gaming", "startup", "process", "privacy", "services"]

_GUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\Z")
_STARTUP_ENTRY = re.compile(r"^(user|machine):[^\\/\x00-\x1f]{1,200}\Z")

POWER_SAVER = "a1841308-3542-4d2b-b34f-5bbd0f7d6b6d"
BALANCED = "381b4222-f694-41f0-9685-ff5bb260df2e"
HIGH_PERFORMANCE = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"

# خدمات معروفة آمنة التعديل فقط؛ لا يُسمح بلمس أي خدمة أخرى عبر المساعد
SERVICES = (
    "DiagTrack",
    "dmwappushservice",
    "SysMain",
    "WSearch",
    "XblGameSave",
    "MapsBroker",
    "Fax",
    "RetailDemo",
)
_SERVICE_NAME = re.compile(rf"^({'|'.join(SERVICES)})$")


class TweakError(Exception):
    """رفض برمز قابل للترجمة في الواجهة."""

    def __init__(self, code: str, **params: object) -> None:
        super().__init__(code)
        self.code = code
        self.params = params


@dataclass(frozen=True)
class TweakSpec:
    id: str
    kind: Kind
    category: Category
    requires_admin: bool
    requires_reboot: bool = False
    choices: tuple[str, ...] = ()
    choice_pattern: re.Pattern[str] | None = None
    minimum: int | None = None
    maximum: int | None = None
    target_pattern: re.Pattern[str] | None = None
    # نطاقات هدف تحتاج مديرًا حتى لو كان الإعداد نفسه لا يحتاجه (machine:)
    admin_scopes: tuple[str, ...] = ()

    @property
    def targeted(self) -> bool:
        return self.target_pattern is not None


def _toggle(
    tweak_id: str, category: Category, admin: bool = False, reboot: bool = False
) -> TweakSpec:
    return TweakSpec(tweak_id, "toggle", category, requires_admin=admin, requires_reboot=reboot)


CATALOG: dict[str, TweakSpec] = {
    spec.id: spec
    for spec in (
        TweakSpec(
            "power_plan",
            "choice",
            "power",
            requires_admin=False,
            choices=(BALANCED, HIGH_PERFORMANCE, POWER_SAVER),
            choice_pattern=_GUID,
        ),
        TweakSpec("game_mode", "toggle", "gaming", requires_admin=False),
        TweakSpec("hags", "toggle", "gpu", requires_admin=True, requires_reboot=True),
        # الحدود الثابتة للتعقل فقط؛ حدود الكرت الفعلية يفرضها المشغّل من NVML
        TweakSpec("gpu_power_limit", "range", "gpu", requires_admin=True, minimum=10, maximum=1000),
        TweakSpec(
            "startup_app",
            "toggle",
            "startup",
            requires_admin=False,
            target_pattern=_STARTUP_ENTRY,
            admin_scopes=("machine",),
        ),
        TweakSpec(
            "process_priority",
            "choice",
            "process",
            requires_admin=True,
            choices=("normal", "above_normal", "high"),
            target_pattern=EXE_NAME,
        ),
        TweakSpec(
            "service_startup",
            "choice",
            "services",
            requires_admin=True,
            requires_reboot=True,
            choices=("automatic", "manual", "disabled"),
            target_pattern=_SERVICE_NAME,
        ),
        # إعدادات تشغيل/إيقاف بقيمة سجل واحدة؛ True = الميزة تعمل كما في ويندوز الافتراضي
        _toggle("telemetry", "privacy", admin=True),
        _toggle("advertising_id", "privacy"),
        _toggle("tailored_experiences", "privacy"),
        _toggle("promoted_apps", "privacy"),
        _toggle("search_web_results", "privacy"),
        _toggle("copilot", "privacy"),
        _toggle("widgets", "privacy", admin=True),
        _toggle("activity_history", "privacy", admin=True),
        _toggle("game_capture", "gaming"),
        _toggle("background_apps", "power"),
        _toggle("power_throttling", "power", admin=True, reboot=True),
        _toggle("visual_effects_performance", "power"),
    )
}


def spec_of(tweak_id: str) -> TweakSpec:
    spec = CATALOG.get(tweak_id)
    if spec is None:
        raise TweakError("tweak.unknown", tweak=tweak_id)
    return spec


def needs_admin(spec: TweakSpec, target: str) -> bool:
    return spec.requires_admin or target.split(":", 1)[0] in spec.admin_scopes


def validate(spec: TweakSpec, target: str, value: TweakValue, *, restoring: bool = False) -> None:
    """يرفع TweakError إن لم يكن الهدف أو القيمة ضمن المسموح لهذا الإعداد."""
    _validate_target(spec, target)
    if value is None:
        # الاسترجاع قد يعيد "غير موجود"؛ المستخدم لا يختار ذلك مباشرة
        if restoring and spec.kind != "range":
            return
        raise TweakError("tweak.invalid_value", tweak=spec.id)
    if spec.kind == "toggle":
        _require(isinstance(value, bool), spec)
    elif spec.kind == "choice":
        _require(isinstance(value, str) and _is_choice(spec, value), spec)
    else:
        _require(isinstance(value, int) and not isinstance(value, bool), spec)
        _check_range(spec, int(value))


def _validate_target(spec: TweakSpec, target: str) -> None:
    pattern = spec.target_pattern
    valid = (pattern is None and target == "") or (pattern is not None and pattern.match(target))
    if not valid:
        raise TweakError("tweak.invalid_target", tweak=spec.id)


def _is_choice(spec: TweakSpec, value: str) -> bool:
    return value in spec.choices or bool(spec.choice_pattern and spec.choice_pattern.match(value))


def _check_range(spec: TweakSpec, value: int) -> None:
    low, high = spec.minimum, spec.maximum
    if (low is not None and value < low) or (high is not None and value > high):
        raise TweakError("tweak.out_of_range", tweak=spec.id, min=low, max=high)


def _require(condition: bool, spec: TweakSpec) -> None:
    if not condition:
        raise TweakError("tweak.invalid_value", tweak=spec.id)
