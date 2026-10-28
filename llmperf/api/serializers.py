"""تحويل كائنات المجال إلى JSON وبناؤها من طلبات الواجهة مع التحقق."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from llmperf.domain.profile import DEFAULT_LOAD_TIMEOUT_S, ModelProfile, build_argv
from llmperf.services.fit_service import ProfileFit
from llmperf.services.server_supervisor import SupervisorSnapshot

MAX_LOAD_TIMEOUT_S = 1800


def profile_to_dict(profile: ModelProfile) -> dict[str, Any]:
    return {
        "id": profile.id,
        "version": profile.version,
        "binary": str(profile.binary),
        "model": str(profile.model),
        "mmproj": str(profile.mmproj) if profile.mmproj else None,
        "host": profile.host,
        "port": profile.port,
        "load_timeout_s": profile.load_timeout_s,
        "flags": dict(profile.flags),
        "argv": build_argv(profile),
    }


def fit_to_dict(fit: ProfileFit) -> dict[str, Any]:
    return {
        "estimate": asdict(fit.estimate),
        "total_mb": fit.total_mb,
        "free_mb": fit.free_mb,
        "fits": fit.fits,
    }


def snapshot_to_dict(snapshot: SupervisorSnapshot) -> dict[str, Any]:
    data = asdict(snapshot)
    data["state"] = str(snapshot.state)
    return data


def profile_from_body(body: object, profile_id: str) -> ModelProfile:
    """يرفع ValueError عند أي حقل ناقص أو بنوع غير صالح؛ لا نقبل قيمًا لا نفهمها."""
    if not isinstance(body, dict):
        raise ValueError("body must be an object")
    flags = body.get("flags", {})
    if not isinstance(flags, dict) or not all(_valid_flag(k, v) for k, v in flags.items()):
        raise ValueError("flags must map option names to bool, int or str")
    port = body.get("port", 8080)
    timeout = body.get("load_timeout_s", DEFAULT_LOAD_TIMEOUT_S)
    if not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError("invalid port")
    if not isinstance(timeout, int) or not 10 <= timeout <= MAX_LOAD_TIMEOUT_S:
        raise ValueError("invalid load timeout")
    mmproj = body.get("mmproj")
    return ModelProfile(
        id=profile_id,
        version=1,
        binary=Path(_required_text(body, "binary")),
        model=Path(_required_text(body, "model")),
        mmproj=Path(mmproj) if isinstance(mmproj, str) and mmproj else None,
        host=str(body.get("host", "127.0.0.1")),
        port=port,
        load_timeout_s=timeout,
        flags=flags,
    )


def _required_text(body: dict[str, Any], key: str) -> str:
    value = body.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} is required")
    return value


def _valid_flag(key: object, value: object) -> bool:
    return (
        isinstance(key, str)
        and key.startswith("-")
        and isinstance(value, bool | int | str)
        and not (isinstance(value, str) and "\n" in value)
    )
