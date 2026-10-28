"""عميل القياس: طلبات /completion حتمية بطول طلب دقيق، وقراءة timings من الخادم."""

from __future__ import annotations

import httpx

from llmperf.domain.bench import IterationMetrics

# طلب طويل (16k) قد يستغرق دقيقة على كرت متوسط؛ المهلة سخية عمدًا
_COMPLETION_TIMEOUT_S = 600.0
_TOKENIZE_TIMEOUT_S = 10.0
_FILLER_WORD = " hello"
_SEED = 42


class BenchError(Exception):
    def __init__(self, code: str, **params: object) -> None:
        super().__init__(code)
        self.code = code
        self.params = params


class CompletionClient:
    def __init__(self, base_url: str, client: httpx.AsyncClient) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = client

    async def token_ids(self, count: int) -> list[int]:
        """رمز واحد مكرر count مرة: طول الطلب يساوي count تمامًا (Ruling R4)."""
        payload = await self._post("/tokenize", {"content": _FILLER_WORD}, _TOKENIZE_TIMEOUT_S)
        tokens = payload.get("tokens") if isinstance(payload, dict) else None
        if not tokens:
            raise BenchError("bench.tokenize_failed")
        token = tokens[0]
        return [int(token["id"] if isinstance(token, dict) else token)] * count

    async def run(self, prompt_ids: list[int], n_predict: int) -> IterationMetrics:
        body = {
            "prompt": prompt_ids,
            "n_predict": n_predict,
            "temperature": 0,
            "seed": _SEED,
            "cache_prompt": False,
            "ignore_eos": True,
            "stream": False,
        }
        payload = await self._post("/completion", body, _COMPLETION_TIMEOUT_S)
        timings = payload.get("timings") if isinstance(payload, dict) else None
        if not isinstance(timings, dict):
            raise BenchError("bench.no_timings")
        try:
            return IterationMetrics(
                # زمن معالجة الطلب في الخادم (Ruling R5)، وليس زمن الشبكة
                ttft_ms=float(timings["prompt_ms"]),
                prompt_tps=float(timings["prompt_per_second"]),
                gen_tps=float(timings["predicted_per_second"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise BenchError("bench.no_timings") from exc

    async def _post(self, path: str, body: dict[str, object], timeout: float) -> object:
        try:
            response = await self._client.post(
                f"{self._base_url}{path}", json=body, timeout=timeout
            )
        except httpx.HTTPError as exc:
            raise BenchError("bench.server_unreachable") from exc
        if response.status_code != 200:
            raise BenchError("bench.server_error", status=response.status_code)
        try:
            return response.json()
        except ValueError as exc:
            raise BenchError("bench.server_error", status=response.status_code) from exc
