"""Validate generated references and translations without starting HA."""
from copy import deepcopy
import re
import pytest

from scripts.build_manual import COMPONENT, DOCS, ROOT, generate, load


def test_manual_outputs():
    sources = load()
    assert len(sources["de"]["chapters"]) == 9
    assert len(sources["de"]["sections"]) >= 50
    assert len(sources["de"]["art"]) >= 9
    assert not (DOCS / "Anleitung.html").exists()
    for path, content in generate(sources).items():
        assert path.read_text() == content
        if path.suffix == ".md":
            assert "Anleitung.html" not in content
            for link in re.findall(r"\]\(([^)]+)\)", content):
                if link.startswith("#"):
                    assert f'<a name="{link[1:]}"></a>' in content
                else:
                    assert (path.parent / link).is_file()
    assert "Anleitung.html" not in (ROOT / "README.md").read_text()


def test_manual_second_language():
    sources = load()
    en = sources["en"] = deepcopy(sources["de"])
    en["ui"]["title"] = "Mock manual"
    en["sections"]["s001"][1] = "Mock section"
    en["art"]["curve"]["labels"][0] = "Mock voltage"
    en["art"]["curve"]["alt"] = "Mock chart"
    rendered = generate(sources)
    md = rendered[DOCS / "Anleitung.en.md"]
    panel = rendered[COMPONENT / "frontend/mc3000-manual.en.js"]
    assert "Mock manual" not in rendered[COMPONENT / "frontend/mc3000-manual.js"]
    assert "Mock voltage" in rendered[DOCS / "assets/anleitung-curve.en.svg"]
    for name in ("Mock manual", "Mock section", "Mock chart"):
        assert name in md and name in panel
    assert "Mock voltage" in panel
    assert "Mock manual" not in rendered[DOCS / "Anleitung.md"]
    en["sections"]["s001"][3] = "unknown"
    with pytest.raises(ValueError):
        generate(sources)


def test_english_matches_german_structure():
    sources = load()
    de, en = sources["de"], sources["en"]
    for key, (chapter, title, paragraphs, image) in de["sections"].items():
        translated = en["sections"][key]
        assert translated[0] == chapter and translated[3] == image
        assert translated[1] != title and len(translated[2]) == len(paragraphs)
    assert "English user guide" in (ROOT / "README.md").read_text()
