"""The notes of every release are taken from the CHANGELOG."""
from pathlib import Path


def test_newest_section_ends_with_the_beta_note():
    """Several chargers stay marked as beta, in final versions too."""
    text = (Path(__file__).parent.parent / "CHANGELOG.md").read_text(encoding="utf-8")
    newest = text.split("\n## ")[1].strip().splitlines()
    assert newest[-1].startswith("- **Mehrere Ladegeräte sind eine Betafunktion.**")
    assert "/issues" in newest[-1]
