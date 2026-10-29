"""حارس البنية: يفشل فور أن تستورد طبقة داخلية طبقة خارجية."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "llmperf"

# الطبقة ← الطبقات الممنوع استيرادها منها
FORBIDDEN = {
    "domain": ("llmperf.adapters", "llmperf.services", "llmperf.api", "llmperf.shell"),
    "services": ("llmperf.adapters", "llmperf.api", "llmperf.shell"),
    "adapters": ("llmperf.services", "llmperf.api", "llmperf.shell", "llmperf.helper"),
    # المساعد المرفوع جذر تركيب خاص: لا يعرف الخدمات ولا الـAPI ولا نافذة الأداة
    "helper": ("llmperf.services", "llmperf.api", "llmperf.shell.window", "llmperf.shell.main"),
}


def imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
        elif isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
    return names


def test_inner_layers_never_import_outer_layers():
    violations = []
    for layer, forbidden in FORBIDDEN.items():
        for path in (ROOT / layer).rglob("*.py"):
            for name in imports(path):
                if name.startswith(forbidden):
                    violations.append(f"{layer}/{path.name} imports {name}")
    assert violations == []
