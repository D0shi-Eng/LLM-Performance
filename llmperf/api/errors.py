"""صيغة الأخطاء الموحدة: رمز ومعاملات فقط، والواجهة تتولى الترجمة."""

from __future__ import annotations

from typing import Any

from fastapi.responses import JSONResponse


def error(code: str, status: int, **params: Any) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "params": params}})
