"""كل رمز خطأ قد تُرجعه الخلفية يجب أن يملك نصًا مترجمًا في الواجهة بالعربية والإنجليزية."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODE_CALLS = re.compile(
    r"""(?:(?:error|StartRefused|BenchRefused|TuneRefused|ProfileError|BenchError|TweakError|LibraryError|ChatError|_fail)\(|HelperResponse\(False,)\s*"([a-z_]+\.[a-z_]+)\"""",
)


def backend_codes() -> set[str]:
    codes: set[str] = set()
    for path in (ROOT / "llmperf").rglob("*.py"):
        codes.update(CODE_CALLS.findall(path.read_text(encoding="utf-8")))
    return codes


def test_every_backend_error_code_is_translated():
    assert len(backend_codes()) > 20
    for lang in ("ar", "en"):
        catalog = json.loads(
            (ROOT / "ui" / "src" / "i18n" / f"{lang}.json").read_text(encoding="utf-8")
        )
        missing = sorted(c for c in backend_codes() if c.replace(".", "_") not in catalog["codes"])
        assert missing == [], f"{lang}: {missing}"
