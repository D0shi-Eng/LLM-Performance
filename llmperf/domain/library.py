"""مكتبة النماذج: أسماء مستودعات وملفات Hugging Face الصالحة، وتقدير الملاءمة قبل التنزيل.

التقدير من حجم الملف وحده (لا بيانات GGUF قبل التنزيل)، لذلك يُعرض كتقدير صريح؛
التقدير الدقيق بالطبقات وKV يحدث بعد التنزيل عبر حاسبة الملاءمة الحالية.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

# كل جزء يبدأ بحرف أو رقم ولا يحوي ".." أبدًا: الاسم يدخل في رابط ومسار مجلد
REPO_ID = re.compile(r"^(?!.*\.\.)[A-Za-z0-9][\w.-]{0,95}/[A-Za-z0-9][\w.-]{0,95}\Z")
GGUF_PATH = re.compile(r"^(?!.*\.\.)[\w./ -]{1,200}\.gguf\Z", re.IGNORECASE)
_SPLIT_PART = re.compile(r"-\d{5}-of-\d{5}\.gguf$", re.IGNORECASE)
_MIB = 1024 * 1024
# هامش السياق (~8k) ومخازن الحساب فوق الأوزان
_RUNTIME_OVERHEAD_MB = 1024

Fit = Literal["fits", "tight", "offload", "too_big"]


class LibraryError(Exception):
    def __init__(self, code: str, **params: object) -> None:
        super().__init__(code)
        self.code = code
        self.params = params


@dataclass(frozen=True)
class HubModel:
    id: str
    downloads: int
    likes: int


@dataclass(frozen=True)
class HubFile:
    path: str
    size: int
    sha256: str | None


def check_repo(repo: object) -> str:
    if not isinstance(repo, str) or not REPO_ID.match(repo):
        raise LibraryError("library.invalid_repo")
    return repo


def is_model_file(path: str) -> bool:
    """ملف نموذج قابل للتشغيل وحده: لا أجزاء مقسمة ولا معالج صور (mmproj)."""
    name = path.rsplit("/", 1)[-1].lower()
    return bool(GGUF_PATH.match(path)) and not _SPLIT_PART.search(path) and "mmproj" not in name


def fit_by_size(size_bytes: int, vram_total_mb: int, ram_total_mb: int) -> Fit:
    weights_mb = size_bytes / _MIB
    if weights_mb * 1.1 + _RUNTIME_OVERHEAD_MB <= vram_total_mb * 0.92:
        return "fits"
    if weights_mb <= vram_total_mb * 0.98:
        return "tight"
    # الجزء الزائد يذهب للرام مع تنازل كبير في السرعة
    if weights_mb <= vram_total_mb + ram_total_mb * 0.6:
        return "offload"
    return "too_big"


def profile_id_for(path: str) -> str:
    stem = path.rsplit("/", 1)[-1][: -len(".gguf")]
    slug = re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-")[:48].rstrip("-")
    return slug or "model"
