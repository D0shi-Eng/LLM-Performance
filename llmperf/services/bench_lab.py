"""مختبر الأداء: قياس عادل وقابل للتكرار لخادم جاهز وخامل وكرت بارد.

الترتيب: بوابات (لا قياس آخر، الخادم جاهز، لا طلبات جارية) ← انتظار التبريد حتى
120 ثانية ← بصمة البيئة ← لكل حالة: تسخين مُهمل ثم N تكرار ← حفظ النتيجة دائمًا،
حتى الملغاة والفاشلة، لأن معرفة سبب الفشل جزء من القياس.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

from llmperf.domain.bench import (
    DEFAULT_CASES,
    BenchCase,
    BenchError,
    BenchRun,
    CaseResult,
    EnvFingerprint,
    IterationMetrics,
    cases_for,
)
from llmperf.domain.ports import GpuSource
from llmperf.domain.telemetry import primary_bottleneck

_log = logging.getLogger(__name__)

COOL_TEMP_C = 50
COOL_WAIT_S = 120
COOL_POLL_S = 2

Phase = Literal["preparing", "cooling", "warmup", "measuring", "completed", "cancelled", "failed"]


class BenchClient(Protocol):
    async def token_ids(self, count: int) -> list[int]: ...

    async def run(self, prompt_ids: list[int], n_predict: int) -> IterationMetrics: ...


class RunSink(Protocol):
    def save(self, run: BenchRun) -> int: ...


@dataclass(frozen=True)
class ServerInfo:
    ready: bool
    n_ctx: int | None
    busy: int
    build: str


@dataclass(frozen=True)
class BenchRequest:
    target_url: str
    label: str
    profile_id: str | None
    profile_version: int | None
    profile_hash: str
    cases: Sequence[BenchCase] = DEFAULT_CASES
    repeats: int = 5
    warmup: int = 1


@dataclass(frozen=True)
class BenchProgress:
    phase: Phase
    case_index: int = 0
    case_count: int = 0
    iteration: int = 0
    repeats: int = 0
    temp_c: int | None = None


class BenchRefused(Exception):
    def __init__(self, code: str, **params: object) -> None:
        super().__init__(code)
        self.code = code
        self.params = params


@dataclass(frozen=True)
class BenchLabDeps:
    client_factory: Callable[[str], BenchClient]
    server_info: Callable[[str], Awaitable[ServerInfo]]
    gpu: GpuSource
    fingerprint: Callable[[str, str], EnvFingerprint]
    store: RunSink
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep
    now: Callable[[], float] = time.time


class _Cancelled(Exception):
    pass


class BenchLab:
    def __init__(self, deps: BenchLabDeps) -> None:
        self._deps = deps
        self._running = False
        self._cancel_requested = False
        self._subscribers: set[asyncio.Queue[BenchProgress]] = set()

    @property
    def running(self) -> bool:
        return self._running

    def cancel(self) -> None:
        if self._running:
            self._cancel_requested = True

    async def cancel_async(self) -> None:
        """صيغة متوافقة مع ThermalGuard الذي ينتظر دالة غير متزامنة."""
        self.cancel()

    def subscribe(self) -> asyncio.Queue[BenchProgress]:
        queue: asyncio.Queue[BenchProgress] = asyncio.Queue(maxsize=100)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[BenchProgress]) -> None:
        self._subscribers.discard(queue)

    async def run(self, request: BenchRequest) -> BenchRun:
        if self._running:
            raise BenchRefused("bench.busy")
        self._running = True
        self._cancel_requested = False
        try:
            return await self._run(request)
        except BenchRefused:
            # رفض متأخر (الكرت لم يبرد، الخادم صار مشغولًا): الواجهة يجب أن تخرج من "التحضير"
            self._publish(BenchProgress("failed"))
            raise
        finally:
            self._running = False

    async def preflight(self, request: BenchRequest) -> ServerInfo:
        """البوابات السريعة دون قياس؛ ترفع BenchRefused بسبب واضح."""
        if self._running:
            raise BenchRefused("bench.busy")
        info = await self._deps.server_info(request.target_url)
        if not info.ready:
            raise BenchRefused("bench.server_not_ready")
        if info.busy > 0:
            raise BenchRefused("bench.server_busy", busy=info.busy)
        return info

    async def _run(self, request: BenchRequest) -> BenchRun:
        self._publish(BenchProgress("preparing"))
        _log.info(
            "Benchmark '%s' started on %s (%d repeats)",
            request.label,
            request.target_url,
            request.repeats,
        )
        info = await self._deps.server_info(request.target_url)
        if not info.ready:
            raise BenchRefused("bench.server_not_ready")
        if info.busy > 0:
            raise BenchRefused("bench.server_busy", busy=info.busy)
        temp_start = await self._wait_until_cool()
        fingerprint = await asyncio.to_thread(
            self._deps.fingerprint, info.build, request.profile_hash
        )
        kept, skipped = cases_for(info.n_ctx or 10**9, request.cases)
        client = self._deps.client_factory(request.target_url)

        results: list[CaseResult] = []
        throttle: set[str] = set()
        status: Literal["completed", "cancelled", "failed"] = "completed"
        error_code: str | None = None
        try:
            for index, case in enumerate(kept):
                iterations = await self._measure_case(
                    client, request, case, index, len(kept), throttle
                )
                results.append(CaseResult.from_iterations(case, iterations))
        except _Cancelled:
            status = "cancelled"
        except BenchError as exc:
            status, error_code = "failed", exc.code

        reading = self._deps.gpu.read()
        run = BenchRun(
            id=None,
            created_at=self._deps.now(),
            label=request.label,
            target_url=request.target_url,
            profile_id=request.profile_id,
            profile_version=request.profile_version,
            fingerprint=fingerprint,
            cases=results,
            skipped=skipped,
            temp_start_c=temp_start,
            temp_end_c=reading.temp_c if reading else None,
            throttle_seen=sorted(throttle),
            status=status,
            error_code=error_code,
        )
        saved = BenchRun(**{**run.__dict__, "id": self._deps.store.save(run)})
        self._publish(BenchProgress(status))
        _log.info("Benchmark '%s' %s (run #%s)", request.label, status, saved.id)
        return saved

    async def _measure_case(
        self,
        client: BenchClient,
        request: BenchRequest,
        case: BenchCase,
        index: int,
        count: int,
        throttle: set[str],
    ) -> list[IterationMetrics]:
        prompt = await client.token_ids(case.prompt_tokens)
        measured: list[IterationMetrics] = []
        total = request.warmup + request.repeats
        for iteration in range(total):
            self._check_cancel()
            warming = iteration < request.warmup
            self._publish(
                BenchProgress(
                    "warmup" if warming else "measuring",
                    case_index=index,
                    case_count=count,
                    iteration=iteration - request.warmup + 1,
                    repeats=request.repeats,
                )
            )
            metrics = await client.run(prompt, case.gen_tokens)
            self._note_throttle(throttle)
            self._check_cancel()
            if not warming:
                measured.append(metrics)
        return measured

    async def _wait_until_cool(self) -> int | None:
        waited = 0.0
        while True:
            reading = self._deps.gpu.read()
            if reading is None or reading.temp_c < COOL_TEMP_C:
                return reading.temp_c if reading else None
            if waited >= COOL_WAIT_S:
                raise BenchRefused("bench.gpu_hot", temp_c=reading.temp_c, limit_c=COOL_TEMP_C)
            self._publish(BenchProgress("cooling", temp_c=reading.temp_c))
            await self._deps.sleep(COOL_POLL_S)
            waited += COOL_POLL_S

    def _note_throttle(self, throttle: set[str]) -> None:
        reading = self._deps.gpu.read()
        reason = primary_bottleneck(reading.throttle) if reading else None
        if reason is not None:
            throttle.add(str(reason))

    def _check_cancel(self) -> None:
        if self._cancel_requested:
            raise _Cancelled

    def _publish(self, progress: BenchProgress) -> None:
        for queue in self._subscribers:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(progress)
