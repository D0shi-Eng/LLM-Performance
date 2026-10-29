"""عميل Hugging Face: بحث عن نماذج GGUF، قائمة الملفات، وتنزيل مستأنف مع تحقق sha256.

العنوان ثابت (huggingface.co)؛ المستخدم لا يمرر روابط أبدًا، بل اسم مستودع واسم ملف
يُتحقق منهما مسبقًا، فلا يمكن توجيه الأداة لأي خادم آخر.
"""

from __future__ import annotations

import hashlib
import threading
from collections.abc import Callable
from pathlib import Path
from urllib.parse import quote

import httpx

from llmperf.domain.library import HubFile, HubModel, LibraryError

HUB = "https://huggingface.co"
_CHUNK = 1024 * 1024
_TIMEOUT = httpx.Timeout(30.0, read=60.0)

Progress = Callable[[int, int], None]


class HubClient:
    def __init__(self, client: httpx.Client) -> None:
        self._client = client

    def search(self, query: str, limit: int = 20) -> list[HubModel]:
        data = self._get_json(
            "/api/models",
            {"search": query, "filter": "gguf", "sort": "downloads", "limit": limit},
        )
        return [
            HubModel(str(item["id"]), int(item.get("downloads") or 0), int(item.get("likes") or 0))
            for item in data
            if isinstance(item, dict) and "id" in item
        ]

    def files(self, repo: str) -> list[HubFile]:
        data = self._get_json(f"/api/models/{repo}/tree/main", {"recursive": "true"})
        found: list[HubFile] = []
        for item in data:
            if not isinstance(item, dict) or item.get("type") != "file":
                continue
            lfs = item.get("lfs") if isinstance(item.get("lfs"), dict) else {}
            found.append(HubFile(str(item["path"]), int(item.get("size") or 0), lfs.get("oid")))
        return found

    def download(
        self,
        repo: str,
        file: HubFile,
        dest: Path,
        progress: Progress,
        cancel: threading.Event,
    ) -> None:
        """يكمل من ملف .part إن وُجد؛ يرفع LibraryError عند الإلغاء أو عدم تطابق البصمة."""
        part = dest.with_name(dest.name + ".part")
        dest.parent.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256()
        done = _hash_existing(part, digest)
        url = f"{HUB}/{repo}/resolve/main/{quote(file.path)}"
        headers = {"Range": f"bytes={done}-"} if done else {}
        try:
            with self._client.stream(
                "GET", url, headers=headers, timeout=_TIMEOUT, follow_redirects=True
            ) as response:
                if response.status_code == 200 and done:
                    # الخادم تجاهل الاستئناف: نبدأ من الصفر بدل إلحاق ملف كامل بنهايته
                    done, digest = 0, hashlib.sha256()
                    part.unlink(missing_ok=True)
                elif response.status_code not in (200, 206):
                    raise LibraryError("library.download_failed", status=response.status_code)
                with part.open("ab") as handle:
                    for chunk in response.iter_bytes(_CHUNK):
                        if cancel.is_set():
                            raise LibraryError("library.cancelled")
                        handle.write(chunk)
                        digest.update(chunk)
                        done += len(chunk)
                        progress(done, file.size)
        except httpx.HTTPError as exc:
            raise LibraryError("library.download_failed", reason=type(exc).__name__) from exc
        if file.sha256 and digest.hexdigest() != file.sha256:
            part.unlink(missing_ok=True)
            raise LibraryError("library.checksum_mismatch")
        part.replace(dest)

    def _get_json(self, path: str, params: dict[str, object]) -> list[object]:
        try:
            response = self._client.get(f"{HUB}{path}", params=params, timeout=_TIMEOUT)
        except httpx.HTTPError as exc:
            raise LibraryError("library.hub_unreachable", reason=type(exc).__name__) from exc
        if response.status_code == 404:
            raise LibraryError("library.repo_not_found")
        if response.status_code != 200:
            raise LibraryError("library.hub_unreachable", status=response.status_code)
        data = response.json()
        return data if isinstance(data, list) else []


def _hash_existing(part: Path, digest: hashlib._Hash) -> int:
    if not part.exists():
        return 0
    size = 0
    with part.open("rb") as handle:
        while chunk := handle.read(_CHUNK):
            digest.update(chunk)
            size += len(chunk)
    return size
