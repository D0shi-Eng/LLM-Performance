"""بروتوكول المساعد بصلاحيات المدير: قائمة عمليات مغلقة، ورسائل JSON صغيرة.

الطرفان (الأداة والمساعد) يستخدمان نفس التحقق، فلا يصل للمساعد طلب لا يعرفه الكتالوج.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from llmperf.domain.games import CAPTURE_MAX_S, CAPTURE_MIN_S, is_exe_name
from llmperf.domain.tweaks import TweakError, TweakValue, spec_of, validate

MAX_MESSAGE = 4096
OPS = ("ping", "write", "restore_point", "capture_frames")
_FIELDS = {"op", "tweak", "target", "value"}


@dataclass(frozen=True)
class HelperRequest:
    op: str
    tweak: str = ""
    target: str = ""
    value: TweakValue = None


@dataclass(frozen=True)
class HelperResponse:
    ok: bool
    code: str | None = None
    params: dict[str, Any] = field(default_factory=dict)


def encode_request(request: HelperRequest) -> bytes:
    body: dict[str, object] = {"op": request.op}
    if request.op == "write":
        body |= {"tweak": request.tweak, "target": request.target, "value": request.value}
    elif request.op == "capture_frames":
        body |= {"target": request.target, "value": request.value}
    return json.dumps(body).encode()


def decode_request(raw: bytes) -> HelperRequest:
    """يرفع TweakError لأي طلب خارج القائمة المغلقة أو بقيم غير صالحة."""
    data = _load(raw)
    if not isinstance(data, dict) or not set(data) <= _FIELDS or data.get("op") not in OPS:
        raise TweakError("helper.bad_request")
    if data["op"] == "capture_frames":
        return _capture_request(data)
    if data["op"] != "write":
        if set(data) != {"op"}:
            raise TweakError("helper.bad_request")
        return HelperRequest(data["op"])
    tweak, target, value = data.get("tweak"), data.get("target"), data.get("value")
    if not isinstance(tweak, str) or not isinstance(target, str):
        raise TweakError("helper.bad_request")
    # الاسترجاع مسموح هنا لأن التراجع عن تغيير قد يعيد "غير موجود"
    validate(spec_of(tweak), target, value, restoring=True)
    return HelperRequest("write", tweak, target, value)


def _capture_request(data: dict[str, object]) -> HelperRequest:
    """التقاط إطارات لبرنامج باسم ملفه فقط ولمدة محدودة؛ المسار يحدده المساعد لا الطلب."""
    process, seconds = data.get("target"), data.get("value")
    if set(data) != {"op", "target", "value"} or not is_exe_name(process):
        raise TweakError("helper.bad_request")
    if not isinstance(seconds, int) or isinstance(seconds, bool):
        raise TweakError("helper.bad_request")
    if not CAPTURE_MIN_S <= seconds <= CAPTURE_MAX_S:
        raise TweakError("capture.invalid_duration", min=CAPTURE_MIN_S, max=CAPTURE_MAX_S)
    return HelperRequest("capture_frames", target=str(process), value=seconds)


def encode_response(response: HelperResponse) -> bytes:
    return json.dumps(
        {"ok": response.ok, "code": response.code, "params": response.params}
    ).encode()


def decode_response(raw: bytes) -> HelperResponse:
    data = _load(raw)
    if not isinstance(data, dict) or not isinstance(data.get("ok"), bool):
        return HelperResponse(False, "helper.bad_response")
    params = data.get("params") if isinstance(data.get("params"), dict) else {}
    return HelperResponse(data["ok"], data.get("code"), params)


def _load(raw: bytes) -> object:
    if len(raw) > MAX_MESSAGE:
        raise TweakError("helper.bad_request")
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise TweakError("helper.bad_request") from exc
