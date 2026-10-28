"""مسارات مختبر الأداء: تشغيل قياس، إلغاؤه، عرض النتائج، ومقارنة نتيجتين."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import asdict
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from llmperf.api.context import ApiContext
from llmperf.api.errors import error
from llmperf.domain.bench import DEFAULT_CASES, BenchCase, BenchRun, compare_runs
from llmperf.domain.profile import profile_hash
from llmperf.services.bench_lab import BenchRefused, BenchRequest
from llmperf.services.server_supervisor import SupervisorState

_log = logging.getLogger(__name__)
MAX_REPEATS = 20
MAX_LABEL = 80


def register(app: FastAPI, ctx: ApiContext) -> None:
    background: set[asyncio.Task[object]] = set()

    @app.post("/api/bench/run")
    async def run(request: Request) -> Response:
        try:
            bench_request = _build_request(ctx, await request.json())
        except BenchRefused as refused:
            return error(refused.code, 409, **refused.params)
        except (ValueError, TypeError):
            return error("bench.invalid_request", 422, max_repeats=MAX_REPEATS)
        try:
            await ctx.lab.preflight(bench_request)
        except BenchRefused as refused:
            return error(refused.code, 409, **refused.params)
        task = asyncio.create_task(_run(ctx, bench_request))
        background.add(task)
        task.add_done_callback(background.discard)
        return JSONResponse({"running": True}, status_code=202)

    @app.post("/api/bench/cancel")
    async def cancel() -> Response:
        ctx.lab.cancel()
        return JSONResponse({"running": ctx.lab.running})

    @app.get("/api/bench/status")
    async def status() -> Response:
        return JSONResponse({"running": ctx.lab.running})

    @app.get("/api/bench/runs")
    async def runs(limit: int = 50) -> Response:
        return JSONResponse(
            [run_to_dict(item) for item in ctx.results.list(max(1, min(limit, 200)))]
        )

    @app.get("/api/bench/runs/{run_id}")
    async def one(run_id: int) -> Response:
        item = ctx.results.get(run_id)
        return JSONResponse(run_to_dict(item)) if item else error("bench.run_not_found", 404)

    @app.get("/api/bench/compare")
    async def compare(a: int, b: int) -> Response:
        before, after = ctx.results.get(a), ctx.results.get(b)
        if before is None or after is None:
            return error("bench.run_not_found", 404)
        return JSONResponse(asdict(compare_runs(before, after)))


def run_to_dict(run: BenchRun) -> dict[str, Any]:
    return asdict(run)


def _build_request(ctx: ApiContext, body: object) -> BenchRequest:
    if not isinstance(body, dict):
        raise ValueError("body must be an object")
    repeats = body.get("repeats", 5)
    if not isinstance(repeats, int) or not 1 <= repeats <= MAX_REPEATS:
        raise ValueError("invalid repeats")
    label = str(body.get("label") or "")[:MAX_LABEL]
    cases = _cases(body.get("cases"))
    if body.get("target") == "owned":
        snapshot = ctx.supervisor.snapshot()
        if snapshot.state is not SupervisorState.READY or snapshot.profile_id is None:
            raise BenchRefused("bench.no_managed_server")
        profile = ctx.profiles.get(snapshot.profile_id, snapshot.version)
        return BenchRequest(
            target_url=profile.base_url,
            label=label or f"{profile.id} v{profile.version}",
            profile_id=profile.id,
            profile_version=profile.version,
            profile_hash=profile_hash(profile),
            cases=cases,
            repeats=repeats,
        )
    if body.get("target") != "external":
        raise ValueError("target must be owned or external")
    return BenchRequest(
        target_url=ctx.probe.default_url,
        label=label or "external",
        profile_id=None,
        profile_version=None,
        profile_hash="external",
        cases=cases,
        repeats=repeats,
    )


def _cases(raw: object) -> tuple[BenchCase, ...]:
    if raw is None:
        return DEFAULT_CASES
    if not isinstance(raw, list) or not raw:
        raise ValueError("cases must be a non-empty list")
    cases = tuple(BenchCase(int(c["prompt_tokens"]), int(c["gen_tokens"])) for c in raw)
    if any(not (1 <= c.prompt_tokens <= 131072 and 1 <= c.gen_tokens <= 4096) for c in cases):
        raise ValueError("case out of range")
    return cases


async def _run(ctx: ApiContext, request: BenchRequest) -> object:
    try:
        return await ctx.lab.run(request)
    except BenchRefused as refused:
        _log.warning("Benchmark refused after preflight: %s", refused.code)
        return None
