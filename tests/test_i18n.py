"""Language files: structure, fallback and the server-side translator."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from custom_components.skyrc_mc3000 import i18n

from .test_integration import _custom, setup  # noqa: F401 (fixtures)

ROOT = Path(__file__).resolve().parents[1]


def test_check_script_passes():
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check_translations.py"), "--check"],
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_fallback_chain():
    en = i18n.load_translator("en-US")
    assert en("Bereit") == "Ready"
    assert en("Akku {i} von {n}", i=2, n=4) == "Battery 2 of 4"
    assert en("Entladen", context="Programm") == "Discharge"
    assert en("Entladen") == "Discharging"
    assert en("Gibt es nicht") == "Gibt es nicht"  # missing entry: German
    assert i18n.load_translator("cy")("Bereit") == "Ready"  # no Welsh file: English
    de = i18n.load_translator("de-AT")
    assert de is i18n.GERMAN and de("Akku {i} von {n}", i=1, n=4) == "Akku 1 von 4"


def test_more_specific_language_wins(tmp_path):
    shutil.copy(i18n.LANG_DIR / "en.json", tmp_path / "en.json")
    config = json.loads((i18n.LANG_DIR / "languages.json").read_text(encoding="utf-8"))
    config["languages"]["fr"] = {"name": "Français", "locale": "fr-FR"}
    (tmp_path / "languages.json").write_text(json.dumps(config), encoding="utf-8")
    (tmp_path / "fr.json").write_text(json.dumps({"Bereit": "Prêt"}), encoding="utf-8")
    fr = i18n.load_translator("fr-FR", tmp_path)
    assert fr("Bereit") == "Prêt"
    assert fr("Leer") == i18n.load_translator("en")("Leer")  # not yet French: English


def test_frontend_translator():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    result = subprocess.run([node, str(ROOT / "tools" / "i18n" / "check_msg.mjs")], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stdout + result.stderr


async def test_manager_follows_system_language(hass, setup):
    mgr = setup.runtime_data
    assert mgr.t("Bereit") == "Bereit"  # the fixture sets German
    hass.config.language = "en"
    hass.bus.async_fire("core_config_updated", {})
    await hass.async_block_till_done()
    assert mgr.t("Bereit") == "Ready"


def test_unsafe_entries_are_ignored(tmp_path):
    config = {"base": "de", "fallback": "en", "languages": {"de": {}, "en": {}}}
    (tmp_path / "languages.json").write_text(json.dumps(config), encoding="utf-8")
    (tmp_path / "en.json").write_text(json.dumps({
        "Bereit": "<script>alert(1)</script>",
        "Leer": 'Empty" onmouseover="x',
        "Schacht {slot}": "Slot {other}",
        "Fertig": "Done",
    }), encoding="utf-8")
    en = i18n.load_translator("en", tmp_path)
    assert en("Bereit") == "Bereit" and en("Leer") == "Leer"
    assert en("Schacht {slot}", slot=1) == "Schacht 1"
    assert en("Fertig") == "Done"


async def test_pushes_follow_system_language(hass, setup):
    """Title, text, hint and button of a push in English, also several lines (care summary)."""
    mgr = setup.runtime_data
    calls = []
    hass.services.async_register("notify", "mobile_app_phone", lambda call: calls.append(call.data))
    mgr.t = i18n.load_translator("en")
    mgr._send("Akkupflege", "AA03 · Ausmustern empfohlen. Bitte die Akkudetails prüfen.\nAA04 · Kapazitätstest fällig.",
              ["notify.mobile_app_phone"], [{"action": "x", "title": "Ladegerät ausschalten"}], "Ausschalten: lange drücken")
    await hass.async_block_till_done()
    call = calls[-1]
    assert call["title"] == "Battery care"
    assert call["message"].startswith("AA03 · Retirement recommended. Please check the battery details.\nAA04 · Capacity test due.")
    assert call["message"].endswith("Turn off: long press")
    assert call["data"]["actions"][0] == {"action": "x", "title": "Turn off charger"}
    # one unknown line keeps the whole text German
    mgr._send("Akkupflege", "AA04 · Kapazitätstest fällig.\nEtwas ganz Unbekanntes hier.", ["notify.mobile_app_phone"])
    await hass.async_block_till_done()
    assert calls[-1]["message"] == "AA04 · Kapazitätstest fällig.\nEtwas ganz Unbekanntes hier."


def test_lowercase_names_do_not_block_translation():
    en = i18n.load_translator("en")
    assert en.msg("Schacht 2 (eneloop pro) ist fertig.") == "Slot 2 (eneloop pro) is done."
    assert en.msg("Schacht 2 und 3 laufen noch") == "Schacht 2 und 3 laufen noch"  # German text stays whole



def test_messages_never_half_german():
    """Aborted starts, weak results and advice: completely in English (1.7.2)."""
    import re
    from custom_components.skyrc_mc3000 import protocol, rules

    en = i18n.load_translator("en")
    reasons = [*protocol.ERROR_TEXT_DE.values(), "Lader hat das Programm nicht übernommen",
               "Lader lädt, statt zu entladen", "Lader entlädt, statt zu laden", "Schacht ist nicht angelaufen",
               "Akku ist schon leer, Entladen nicht nötig",
               "Lader hat das Profil nicht übernommen: 900 mA statt 500 mA", "Vorgang wurde am Lader beendet"]
    reasons += [rules.voltage_reason(v, rules.MODELS[k]) for k in ("AA", "18") for v in (300, 2100, 4500)]
    texts = [f"{r}. Gestoppt." for r in reasons] + [f"Schacht 1: {r}. Gestoppt." for r in reasons]
    texts += [f"Schacht 1 ({n}): {r}. Wird gestoppt, bitte am Lader prüfen." for r in reasons for n in ("AA01", "Eneloop")]
    texts += [f"AA01 · {r}. Bitte am Lader prüfen." for r in reasons] + ["Schacht 1: Akku AA09 ist nicht angelegt"]
    texts += [f"Schacht 1 (AA01) ist fertig. Test: {t}." for t in ("65 %, schwach", "65 % (geschätzt), schwach", "schwach")]
    texts += [f"AA01: {a}{p}." for a in ("Nachprüfung empfohlen", "Eingeschränkt verwendbar", "Ausmustern empfohlen") for p in ("", " (65 %)")]
    texts += ["AA01 · Aus in 2 min.", "AA01 · Wird ausgeschaltet.", "AA · Mein Programm: Ladestrom (C) fehlt"]
    german = re.compile(r"\b(Schacht|Akku|Lader|ist|nicht|wird|Wird|Gestoppt|Kurzschluss|Zeitlimit|schwach|empfohlen|fehlt|Aus)\b")
    for text in texts:
        assert not german.search(en.msg(text)), en.msg(text)


def test_hostile_language_file():
    import time
    entries = {f"{{a{i}}}e{{b{i}}}": f"{{a{i}}}e{{b{i}}}" for i in range(80)} | {"{x0}chacht{y0}": "{x0}lot{y0}"}
    text = "Schacht 1 (Eneloop Kueche) ist fertig und erledigt. Test: 95 %."
    start = time.monotonic()
    assert i18n.Translator("xx", entries).msg(text) == text
    assert time.monotonic() - start < 2
    for order in ("clear_notification", " Command_Screen_On ", "TTS", "[x](https://example.org)"):
        assert not i18n.safe_entry("NiMH AA", order)
    assert i18n.safe_entry("Laden", "Charge")
