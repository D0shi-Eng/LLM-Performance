"""Hugging Face وهمي للوضع الوهمي والاختبارات: نتائج ثابتة وتنزيل فوري لملف صغير."""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path

from llmperf.domain.library import HubFile, HubModel, LibraryError

GIB = 1024**3


class FakeHub:
    def search(self, query: str, limit: int = 20) -> list[HubModel]:
        return [
            HubModel("unsloth/Qwen3-30B-A3B-GGUF", 512_000, 900),
            HubModel("bartowski/gemma-3-27b-it-GGUF", 301_000, 640),
        ]

    def files(self, repo: str) -> list[HubFile]:
        if repo.startswith("missing/"):
            raise LibraryError("library.repo_not_found")
        return [
            HubFile("model-Q4_K_M.gguf", int(5 * GIB), None),
            HubFile("model-Q8_0.gguf", int(15.5 * GIB), None),
            HubFile("model-BF16.gguf", 60 * GIB, None),
            HubFile("mmproj-F16.gguf", GIB, None),
        ]

    def download(
        self,
        repo: str,
        file: HubFile,
        dest: Path,
        progress: Callable[[int, int], None],
        cancel: threading.Event,
    ) -> None:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"GGUF")
        progress(file.size, file.size)
