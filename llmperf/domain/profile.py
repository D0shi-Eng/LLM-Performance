"""ملف إعدادات النموذج: بناء أمر llama-server واستيراده من أمر قائم.

مفاتيح الخيارات تُحفظ حرفيًا بشرطاتها ("-ngl"، "--cache-type-k") حتى لا يحدث
أي غموض بين الأسماء القصيرة والطويلة. القيم النصية تُحفظ كما هي ("1.0" تبقى
"1.0") لأن تحويلها لعدد عشري قد يغيّر نصها عند إعادة البناء.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

FlagValue = bool | int | str

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8080
DEFAULT_LOAD_TIMEOUT_S = 180

# خيارات لها حقول مستقلة في الملف ولا تدخل جدول flags
_MODEL_FLAGS = ("-m", "--model")
_MMPROJ_FLAG = "--mmproj"
_HOST_FLAG = "--host"
_PORT_FLAG = "--port"

_WILDCARD_HOSTS = {"0.0.0.0", "::", "[::]"}


class ProfileError(Exception):
    """خطأ في ملف إعدادات برمز قابل للترجمة في الواجهة."""

    def __init__(self, code: str, **params: object) -> None:
        super().__init__(code)
        self.code = code
        self.params = params


_INTEGER = re.compile(r"^-?\d+\Z")
_NUMERIC = re.compile(r"^-?\d+(\.\d+)?\Z")


@dataclass(frozen=True)
class ModelProfile:
    id: str
    version: int
    binary: Path
    model: Path
    mmproj: Path | None
    host: str
    port: int
    load_timeout_s: int
    flags: Mapping[str, FlagValue] = field(default_factory=dict)

    @property
    def base_url(self) -> str:
        # 0.0.0.0 لا يُتصل به على ويندوز؛ الخادم المستمع على كل الواجهات يُوصل إليه محليًا
        host = DEFAULT_HOST if self.host in _WILDCARD_HOSTS else self.host
        return f"http://{host}:{self.port}"


def build_argv(profile: ModelProfile) -> list[str]:
    """يبني قائمة الوسائط كاملة؛ تُنفَّذ بلا shell فلا مجال لحقن أوامر."""
    argv = [str(profile.binary), "-m", str(profile.model)]
    if profile.mmproj is not None:
        argv += [_MMPROJ_FLAG, str(profile.mmproj)]
    argv += [_HOST_FLAG, profile.host, _PORT_FLAG, str(profile.port)]
    for key, value in profile.flags.items():
        if value is False:
            continue
        argv.append(key)
        if value is not True:
            argv.append(str(value))
    return argv


def parse_command(argv: Sequence[str], profile_id: str) -> ModelProfile:
    """يحوّل أمرًا قائمًا إلى ملف إعدادات بنفس المعنى حرفيًا."""
    if not argv:
        raise ValueError("empty command")
    binary, tokens = Path(argv[0]), _split_equals(argv[1:])
    model: Path | None = None
    mmproj: Path | None = None
    host, port = DEFAULT_HOST, DEFAULT_PORT
    flags: dict[str, FlagValue] = {}

    index = 0
    while index < len(tokens):
        key = tokens[index]
        has_value = index + 1 < len(tokens) and _is_value(tokens[index + 1])
        value = tokens[index + 1] if has_value else None
        index += 2 if has_value else 1
        if key in _MODEL_FLAGS and value is not None:
            model = Path(value)
        elif key == _MMPROJ_FLAG and value is not None:
            mmproj = Path(value)
        elif key == _HOST_FLAG and value is not None:
            host = value
        elif key == _PORT_FLAG and value is not None:
            port = int(value)
        elif key in flags:
            # خيار مكرر (--lora a --lora b): لا يمكن تمثيله بأمانة فنرفض بدل حذف قيمة بصمت
            raise ValueError(f"repeated option {key} is not supported")
        else:
            flags[key] = True if value is None else _typed(value)

    if model is None:
        raise ValueError("command has no -m/--model")
    return ModelProfile(
        id=profile_id,
        version=1,
        binary=binary,
        model=model,
        mmproj=mmproj,
        host=host,
        port=port,
        load_timeout_s=DEFAULT_LOAD_TIMEOUT_S,
        flags=flags,
    )


def with_flag(profile: ModelProfile, key: str, value: FlagValue | None) -> ModelProfile:
    """نسخة معدّلة بخيار واحد؛ None يحذف الخيار. الإصدار يحدده المخزن عند الحفظ."""
    flags = dict(profile.flags)
    if value is None:
        flags.pop(key, None)
    else:
        flags[key] = value
    return replace(profile, flags=flags)


def profile_hash(profile: ModelProfile) -> str:
    """بصمة قصيرة للأمر الفعلي؛ تُستخدم لمقارنة القياسات بعدل."""
    digest = hashlib.sha256("\x1f".join(build_argv(profile)).encode()).hexdigest()
    return digest[:12]


def _is_value(token: str) -> bool:
    # "-1" قيمة رقمية وليست خيارًا
    return not token.startswith("-") or bool(_NUMERIC.match(token))


def _typed(value: str) -> FlagValue:
    return int(value) if _INTEGER.match(value) else value


def _split_equals(tokens: Sequence[str]) -> list[str]:
    """--port=8081 يُعامل مثل --port 8081 حتى لا يضيع المنفذ أو المسار."""
    result: list[str] = []
    for token in tokens:
        if token.startswith("--") and "=" in token:
            key, _, value = token.partition("=")
            result.extend([key, value])
        else:
            result.append(token)
    return result
