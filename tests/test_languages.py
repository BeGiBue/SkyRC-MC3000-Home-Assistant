"""Every further language is complete: Home Assistant texts and device dialog."""
import json
import re
from pathlib import Path

import pytest

from custom_components.skyrc_mc3000 import i18n

ROOT = Path(__file__).parents[1] / "custom_components/skyrc_mc3000"
CONFIG = json.loads((ROOT / "frontend/lang/languages.json").read_text(encoding="utf-8"))
OTHERS = [c for c in CONFIG["languages"] if c not in (CONFIG["base"], CONFIG["fallback"])]


def flat(node, path=""):
    if not isinstance(node, dict):
        return {path: node}
    return {k: v for key, value in node.items() for k, v in flat(value, f"{path}/{key}").items()}


@pytest.mark.parametrize("code", OTHERS)
@pytest.mark.parametrize("folder", ["translations", "device_languages"])
def test_complete(code, folder):
    en, other = (flat(json.loads((ROOT / folder / f"{c}.json").read_text(encoding="utf-8"))) for c in ("en", code))
    assert en.keys() == other.keys()
    for key, text in other.items():
        assert text.strip() and "<" not in text, key
        assert sorted(re.findall(r"{\w+}", text)) == sorted(re.findall(r"{\w+}", en[key])), key


def test_latin_american_spanish():
    # Home Assistant falls back to English, not to "es", for these texts
    es, latam = ((ROOT / "translations" / f"{c}.json").read_text(encoding="utf-8") for c in ("es", "es-419"))
    assert es == latam


@pytest.mark.parametrize("code", OTHERS)
def test_same_numbers(code):
    """A limit must not change in translation."""
    def numbers(text):
        return sorted(n.replace(",", ".") for n in re.findall(r"\d+(?:[.,]\d+)?", text.replace("IEC 61951", "")))

    texts = json.loads((ROOT / f"frontend/lang/{code}.json").read_text(encoding="utf-8"))
    # the standard may be named where German only says "Norm"
    wrong = {k: v for k, v in texts.items() if numbers(k) != numbers(v)}
    assert not wrong


@pytest.mark.parametrize("code", [c for c in OTHERS if c in ("es", "fr", "it", "uk")])
def test_decimal_comma_in_messages(code):
    text = i18n.load_translator(code).msg("1,29 V passt nicht zu NiMH")
    assert text.startswith("1,29 V ") and "passt" not in text
