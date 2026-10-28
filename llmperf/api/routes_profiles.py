"""مسارات ملفات الإعدادات: عرض، إنشاء، نسخة جديدة، واستيراد الخوادم الجارية."""

from __future__ import annotations

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from llmperf.adapters.profile_store import ProfileError
from llmperf.api.context import ApiContext
from llmperf.api.errors import error
from llmperf.api.serializers import fit_to_dict, profile_from_body, profile_to_dict
from llmperf.domain.profile import ModelProfile


def register(app: FastAPI, ctx: ApiContext) -> None:
    @app.get("/api/profiles")
    async def list_profiles() -> Response:
        return JSONResponse([profile_to_dict(p) for p in ctx.profiles.list_latest()])

    @app.get("/api/profiles/{profile_id}")
    async def get_profile(profile_id: str, version: int | None = None) -> Response:
        try:
            profile = ctx.profiles.get(profile_id, version)
        except (ProfileError, ValueError):
            return error("profile.not_found", 404, id=profile_id)
        return JSONResponse(_with_fit(ctx, profile))

    @app.post("/api/profiles")
    async def create_profile(request: Request) -> Response:
        body = await _json(request)
        profile_id = body.get("id") if isinstance(body, dict) else None
        if not isinstance(profile_id, str):
            return error("profile.invalid", 422, field="id")
        if _exists(ctx, profile_id):
            return error("profile.exists", 409, id=profile_id)
        return _save(ctx, body, profile_id, status=201)

    @app.put("/api/profiles/{profile_id}")
    async def update_profile(profile_id: str, request: Request) -> Response:
        if not _exists(ctx, profile_id):
            return error("profile.not_found", 404, id=profile_id)
        return _save(ctx, await _json(request), profile_id, status=200)

    @app.post("/api/profiles/import-running")
    async def import_running() -> Response:
        owned = ctx.supervisor.owned_pid()
        result = ctx.importer.import_running_detailed(exclude_pids={owned} if owned else set())
        skipped = [{"pid": item.pid, "reason": item.reason} for item in result.skipped]
        return JSONResponse({"ids": result.imported, "skipped": skipped})


def _save(ctx: ApiContext, body: object, profile_id: str, status: int) -> Response:
    try:
        draft = profile_from_body(body, profile_id)
        saved = ctx.profiles.save_new_version(draft)
    except ProfileError as exc:
        return error(exc.code, 422, **exc.params)
    except ValueError as exc:
        return error("profile.invalid", 422, reason=str(exc))
    return JSONResponse(_with_fit(ctx, saved), status_code=status)


def _with_fit(ctx: ApiContext, profile: ModelProfile) -> dict[str, object]:
    data = profile_to_dict(profile)
    try:
        data["fit"] = fit_to_dict(ctx.fits.evaluate(profile))
    except (OSError, ValueError, KeyError):
        # ملف نموذج تالف أو غير مقروء: نعرض الملف دون تقدير بدل إخفائه
        data["fit"] = None
    return data


def _exists(ctx: ApiContext, profile_id: str) -> bool:
    try:
        return bool(ctx.profiles.versions(profile_id))
    except ValueError:
        return False


async def _json(request: Request) -> object:
    try:
        return await request.json()
    except ValueError:
        return None
