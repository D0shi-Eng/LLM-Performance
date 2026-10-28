"""حفظ نتائج القياس في SQLite: صف لكل قياس، والتفاصيل كـ JSON."""

from __future__ import annotations

import contextlib
import json
import sqlite3
from collections.abc import Iterator
from dataclasses import asdict
from pathlib import Path
from typing import Any

from llmperf.domain.bench import (
    BenchCase,
    BenchRun,
    CaseResult,
    EnvFingerprint,
    IterationMetrics,
    Summary,
)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at REAL NOT NULL,
    label TEXT NOT NULL,
    profile_id TEXT,
    profile_version INTEGER,
    status TEXT NOT NULL,
    payload TEXT NOT NULL
)
"""


class ResultsStore:
    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute(_SCHEMA)

    def save(self, run: BenchRun) -> int:
        with self._connect() as db:
            cursor = db.execute(
                "INSERT INTO runs (created_at, label, profile_id, profile_version, status, payload)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (
                    run.created_at,
                    run.label,
                    run.profile_id,
                    run.profile_version,
                    run.status,
                    json.dumps(_to_payload(run)),
                ),
            )
            return int(cursor.lastrowid or 0)

    def list(self, limit: int = 50) -> list[BenchRun]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT id, payload FROM runs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [_from_payload(row_id, payload) for row_id, payload in rows]

    def get(self, run_id: int) -> BenchRun | None:
        with self._connect() as db:
            row = db.execute("SELECT id, payload FROM runs WHERE id = ?", (run_id,)).fetchone()
        return _from_payload(*row) if row else None

    @contextlib.contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        # "with" على اتصال sqlite يُنهي المعاملة فقط ولا يغلقه؛ الإغلاق صريح هنا
        with contextlib.closing(sqlite3.connect(self._path)) as db, db:
            yield db


def _to_payload(run: BenchRun) -> dict[str, Any]:
    payload = asdict(run)
    payload.pop("id")
    return payload


def _from_payload(run_id: int, payload: str) -> BenchRun:
    data = json.loads(payload)
    return BenchRun(
        id=run_id,
        created_at=data["created_at"],
        label=data["label"],
        target_url=data["target_url"],
        profile_id=data["profile_id"],
        profile_version=data["profile_version"],
        fingerprint=EnvFingerprint(**data["fingerprint"]),
        cases=[_case(item) for item in data["cases"]],
        skipped=[BenchCase(**item) for item in data["skipped"]],
        temp_start_c=data["temp_start_c"],
        temp_end_c=data["temp_end_c"],
        throttle_seen=data["throttle_seen"],
        status=data["status"],
        error_code=data.get("error_code"),
    )


def _case(item: dict[str, Any]) -> CaseResult:
    return CaseResult(
        case=BenchCase(**item["case"]),
        iterations=[IterationMetrics(**i) for i in item["iterations"]],
        ttft_ms=Summary(**item["ttft_ms"]),
        prompt_tps=Summary(**item["prompt_tps"]),
        gen_tps=Summary(**item["gen_tps"]),
    )
