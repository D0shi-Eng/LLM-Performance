import tomllib
from pathlib import Path

from llmperf.i18n.catalog import Catalog

CATALOG_DIR = Path(__file__).resolve().parents[2] / "llmperf" / "i18n"


def flat_keys(node, prefix=""):
    if not isinstance(node, dict):
        return [prefix]
    return [
        k for key, value in node.items() for k in flat_keys(value, f"{prefix}.{key}".strip("."))
    ]


def test_ar_and_en_have_identical_keys():
    ar = tomllib.loads((CATALOG_DIR / "ar.toml").read_text(encoding="utf-8"))
    en = tomllib.loads((CATALOG_DIR / "en.toml").read_text(encoding="utf-8"))
    assert sorted(flat_keys(ar)) == sorted(flat_keys(en))


def test_translate_formats_params():
    assert "82" in Catalog().translate("ar", "thermal.stop", temp_c=82)
    assert "82" in Catalog().translate("en", "thermal.stop", temp_c=82)


def test_unknown_key_falls_back_to_key():
    assert Catalog().translate("en", "nope.missing") == "nope.missing"
