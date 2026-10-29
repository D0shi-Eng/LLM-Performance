"""سجل ويندوز في الذاكرة: للاختبارات والوضع الوهمي، فلا يُلمس السجل الحقيقي أبدًا."""

from __future__ import annotations

from llmperf.domain.ports import Hive


class MemoryRegistry:
    def __init__(self, seed: dict[tuple[str, str], dict[str, object]] | None = None) -> None:
        # المفاتيح لا تفرّق بين الأحرف مثل ويندوز
        self._keys: dict[tuple[str, str], dict[str, object]] = {
            (hive, path.lower()): dict(values) for (hive, path), values in (seed or {}).items()
        }

    def read(self, hive: Hive, path: str, name: str) -> object | None:
        return self._keys.get((hive, path.lower()), {}).get(name)

    def write(self, hive: Hive, path: str, name: str, value: int | str | bytes) -> None:
        self._keys.setdefault((hive, path.lower()), {})[name] = value

    def delete(self, hive: Hive, path: str, name: str) -> None:
        self._keys.get((hive, path.lower()), {}).pop(name, None)

    def values(self, hive: Hive, path: str) -> dict[str, object]:
        return dict(self._keys.get((hive, path.lower()), {}))

    def subkeys(self, hive: Hive, path: str) -> list[str]:
        prefix = path.lower().rstrip("\\") + "\\"
        names = {
            key_path[len(prefix) :].split("\\", 1)[0]
            for key_hive, key_path in self._keys
            if key_hive == hive and key_path.startswith(prefix)
        }
        return sorted(names)
