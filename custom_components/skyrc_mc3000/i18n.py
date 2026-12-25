"""Translations for texts the integration writes itself (pushes, bell, banners).

German is the base language and lives in the code. Other languages are the
same files the card and panel use: frontend/lang/<code>.json, mapping the
German text to its translation. The system language of Home Assistant picks
the file; a missing entry falls back to English and then to German.
"""
from __future__ import annotations

import json
import logging
import re
import time
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

LANG_DIR = Path(__file__).parent / "frontend" / "lang"
_NAME = re.compile(r"\{(\w+)\}")
# Language files are data, never code: translations that could start HTML or
# leave an attribute, or whose placeholders differ from the German text, are
# ignored (same rule as mc3000-i18n.js).
_UNSAFE = re.compile(r"""[<"'`]|javascript:""", re.IGNORECASE)
MAX_NAMES = 8
# Texts the companion app treats as an order instead of a message, and links
# in the notification list: a translation must be neither.
_COMMAND = re.compile(r"\s*(?:clear_notification|clear_badge|delete_alert|remove_channel|request_location_update|command_\w+|update_\w+|tts)\s*", re.IGNORECASE)


def panel_title(hass) -> str:
    """Sidebar entry in the system language; Home Assistant allows only one."""
    return "SkyRC Ladegerät" if str(hass.config.language or "en").lower().startswith("de") else "SkyRC Charger"


def is_command(text: str) -> bool:
    return bool(_COMMAND.fullmatch(text))


def safe_entry(key: Any, value: Any) -> bool:
    if not isinstance(key, str) or not isinstance(value, str) or not value or len(key) > 2000 or len(value) > 2000:
        return False
    if _UNSAFE.search(value) or "](" in value or is_command(value):
        return False
    if sorted(_NAME.findall(key)) != sorted(_NAME.findall(value)):
        return False
    return not re.search(r"\}\s*\{", key) and len(_NAME.findall(key)) <= MAX_NAMES


# placeholders that only stand for numbers or measured values (same as mc3000-i18n.js)
_SLOT = {
    "slot": r"(\d+)", "n": r"(\d+)", "i": r"(\d+)", "count": r"(\d+)", "hours": r"(\d+)", "min": r"(\d+)",
    "slots": r"(\d+(?:, \d+)*)", "voltage": r"([\d.,]+ V)", "cut": r"([\d.,]+ V)", "current": r"([\d.,]+ A)",
    "charge": r"([\d.,]+ A)", "discharge": r"([\d.,]+ A)", "pattern": r"([CD>]+)",
    "num": r"(-?[\d.,]+)", "lo": r"(-?[\d.,]+)", "hi": r"(-?[\d.,]+)",
}
_MAX_FREE = 3
_MIN_FIXED = 6
# Work limit for one message. Real ones need a small part of it; a file full of
# vague templates runs into it and the message simply stays German.
_MAX_TRIES = 20000
_MAX_SECONDS = 0.5


class _TooMuch(Exception):
    """A message needs more work than any real one."""
_GERMAN_WORDS = set("und oder noch nicht ist sind wird werden laufen läuft lief liefen laden lädt bitte mit für bei von zu auf aus nach bis der die das den dem des ein eine einen kein keine schon wurde wurden hat haben kann muss soll gibt seit über unter jetzt nur auch".split())
_SENTENCE = re.compile(r"[.!?]+(\s+)")


class Translator:
    """t("Schacht {slot} läuft noch", slot=2) -> "Slot 2 is still running".

    msg() translates finished German text the same way the card does:
    all or nothing, so a message never ends up half German.
    """

    def __init__(self, language: str = "de", entries: dict[str, str] | None = None) -> None:
        self.language = language
        self._entries = entries or {}
        self._templates: list[tuple[re.Pattern[str], list[str], str, int, bool]] = []
        for key, value in self._entries.items():
            names = _NAME.findall(key)
            if not names or len([n for n in names if n not in _SLOT]) > _MAX_FREE:
                continue
            src = key.split("|", 1)[1] if "|" in key else key
            parts = _NAME.split(src)
            pattern = "".join(_SLOT.get(p, "(.*?)") if i % 2 else re.escape(p) for i, p in enumerate(parts))
            fixed = len(re.sub(r"\s", "", _NAME.sub("", src)))
            self._templates.append((re.compile(f"^{pattern}$", re.S), names, value, fixed, any(n not in _SLOT for n in names)))
        self._templates.sort(key=lambda t: -t[3])
        # German words of this file: a value with one of them is German text, any
        # other lowercase word belongs to a name ("eneloop pro") and stays as it is
        self._words = set(_GERMAN_WORDS)
        for key in self._entries:
            self._words.update(re.findall(r"(?<![A-Za-zÄÖÜäöüß])[a-zäöüß]{3,}", _NAME.sub(" ", key)))
        self._decimal = "," if language.split("-")[0].lower() in ("de", "fr", "es", "it", "nl", "pt", "pl", "cs", "da", "sv", "nb", "fi", "uk") else "."

    def msg(self, text: str | None) -> str | None:
        """Finished German text (a stored message): translated completely or not at all."""
        if not self._entries or not text:
            return text
        self._tries, self._until, self._seen = _MAX_TRIES, time.monotonic() + _MAX_SECONDS, {}
        try:
            lines = [self._msg(line, 0, True) if line.strip() and len(line) <= 500 else (line if not line.strip() else None)
                     for line in text.split("\n")]
        except _TooMuch:
            _LOGGER.warning("Übersetzung abgebrochen, zu viele ungenaue Vorlagen in der Sprachdatei")
            return text
        finally:
            self._seen = {}
        return text if any(line is None for line in lines) else "\n".join(lines)

    def _msg(self, text: str, depth: int, whole: bool) -> str | None:
        key = (text, depth, whole)
        if key not in self._seen:
            self._seen[key] = self._find(text, depth, whole)
        return self._seen[key]

    def _find(self, text: str, depth: int, whole: bool) -> str | None:
        if text in self._entries:
            return self._entries[text]
        if depth > 4:
            return None
        for rx, names, value, fixed, free in self._templates:
            if whole and free and fixed < _MIN_FIXED:
                continue
            self._tries -= 1
            if self._tries < 0 or time.monotonic() > self._until:
                raise _TooMuch
            m = rx.fullmatch(text)
            if not m:
                continue
            args = {}
            for i, n in enumerate(names):
                prog = self._entries.get(f"Programm|{m.group(i + 1)}") if n in ("action", "program") else None
                a = prog or self._arg(m.group(i + 1), depth + 1, n in _SLOT)
                if a is None:
                    break
                args[n] = a
            else:
                return _NAME.sub(lambda x: args.get(x.group(1), x.group(0)), value)
        parts, last = [], 0
        for m in _SENTENCE.finditer(text):
            parts.append((text[last:m.end() - len(m.group(1))], m.group(1)))
            last = m.end()
        if last < len(text):
            parts.append((text[last:], ""))
        if len(parts) > 1:
            out = []
            for sentence, gap in parts:
                tr = self._msg(sentence, depth + 1, True)
                if tr is None:
                    return None
                out.append(tr + gap)
            return "".join(out)
        return None

    def _arg(self, value: str, depth: int, typed: bool) -> str | None:
        if typed:
            return re.sub(r"(\d),(\d)", rf"\g<1>{self._decimal}\g<2>", value)
        one = self._msg(value, depth, False)
        if one is not None:
            return one
        if ", " in value:
            parts = [self._part(p, depth) for p in value.split(", ")]
            if all(p is not None for p in parts):
                return ", ".join(parts)
        return self._keep(value)

    def _part(self, value: str, depth: int) -> str | None:
        out = self._msg(value, depth, False)
        return self._keep(value) if out is None else out

    def _keep(self, value: str) -> str | None:
        """Names, codes and numbers stay; German text without a translation gives None."""
        if any(x in self._entries for x in _SENTENCE.sub("\0", value).split("\0")[1:]):
            return None  # "AA01. Gestoppt" is a name plus another sentence
        if any(re.fullmatch(r"[a-zäöüß]{3,}", w) and w in self._words for w in re.split(r"[\s,.;:()]+", value)):
            return None
        return re.sub(r"(\d),(\d)", rf"\g<1>{self._decimal}\g<2>", value)

    @property
    def is_base(self) -> bool:
        return not self._entries

    def __call__(self, text: str, /, context: str | None = None, **args: Any) -> str:
        out = text
        if self._entries:
            out = (context and self._entries.get(f"{context}|{text}")) or self._entries.get(text) or text
        if args:
            out = _NAME.sub(lambda m: str(args[m.group(1)]) if m.group(1) in args else m.group(0), out)
        return out


GERMAN = Translator()


def _chain(code: str, config: dict[str, Any]) -> list[str]:
    base = config.get("base", "de")
    want = (code or base).lower().replace("_", "-")
    if want.split("-")[0] == base:
        return []
    known = config.get("languages", {})
    chain: list[str] = []
    for c in (want, want.split("-")[0], config.get("fallback", "en")):
        if c and c != base and c in known and c not in chain:
            chain.append(c)
    return chain


def load_translator(code: str, lang_dir: Path = LANG_DIR) -> Translator:
    """Blocking: read the language files for one language code."""
    try:
        config = json.loads((lang_dir / "languages.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        _LOGGER.warning("Sprachliste fehlt, Texte bleiben deutsch")
        return GERMAN
    entries: dict[str, str] = {}
    for c in reversed(_chain(code, config)):  # most specific language last, so it wins
        try:
            data = json.loads((lang_dir / f"{c}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _LOGGER.warning("Sprachdatei %s.json fehlt oder ist fehlerhaft", c)
            continue
        if not isinstance(data, dict):
            continue
        for key, value in data.items():
            if safe_entry(key, value):
                entries[key] = value
            else:
                _LOGGER.warning("Übersetzung in %s.json verworfen: %s", c, str(key)[:80])
    return Translator(code, entries) if entries else GERMAN


async def async_translator(hass: HomeAssistant) -> Translator:
    """Translator for the system language of Home Assistant."""
    return await hass.async_add_executor_job(load_translator, hass.config.language or "de")
