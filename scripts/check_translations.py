"""Check the language files of the SkyRC MC3000 integration.

German is the base language and lives in the code. Each other language is a
file custom_components/skyrc_mc3000/frontend/lang/<code>.json that maps the
German text to its translation. This script lists

* texts in the code that the fallback language (English) does not translate,
* texts that a further language does not translate yet (shown in English),
* placeholders like {slot} that differ between German and a translation,
* translations with characters that could become HTML or script (< " ' `).

python scripts/check_translations.py           report
python scripts/check_translations.py --check   fail on errors (for tests and CI)
python scripts/check_translations.py --missing fr   list what French still lacks
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INTEGRATION = ROOT / "custom_components" / "skyrc_mc3000"
LANG_DIR = INTEGRATION / "frontend" / "lang"
NAME = re.compile(r"\{(\w+)\}")
# same rule as mc3000-i18n.js and i18n.py: translations are data, never markup
UNSAFE = re.compile(r"""[<"'`]|javascript:|\]\(""", re.IGNORECASE)
COMMAND = re.compile(r"\s*(?:clear_notification|clear_badge|delete_alert|remove_channel|request_location_update|command_\w+|update_\w+|tts)\s*", re.IGNORECASE)

# _t("Text"), _t("Text", {...}, "Kontext") in JavaScript; t("Text") in Python
JS_CALL = re.compile(r"""(?:\b_t|(?<![\w.])T|\bL\.t)\(\s*(["'])((?:\\.|(?!\1).)*)\1(?:\s*,\s*[^,()]*(?:\([^()]*\))?[^,()]*\s*,\s*(["'])(\w+)\3)?""")
JS_TEMPLATE = re.compile(r"""(?:\b_t|(?<![\w.])T|\bL\.t)\(\s*`([^`$]*)`""")
JS_TERNARY = re.compile(r'(?:\b_t|(?<![\w.])T|\bL\.t)\(\s*[^"\'`()]+\?\s*"([^"]*)"\s*:\s*"([^"]*)"')
PY_CALL = re.compile(r"""\b(?:self\.t|_t|tr)\(\s*(["'])((?:\\.|(?!\1).)*)\1(?:[^()]*?context\s*=\s*(["'])(\w+)\3)?""")


def _unescape(text: str) -> str:
    return text.encode("utf-8").decode("unicode_escape").encode("latin-1").decode("utf-8")


def keys_in_code() -> dict[str, set[str]]:
    """Literal texts passed to the translator, with the files they appear in."""
    found: dict[str, set[str]] = {}
    for path in sorted((INTEGRATION / "frontend").glob("mc3000-*.js")):
        if path.name.startswith("mc3000-manual"):
            continue  # the guide has its own files in manual/
        src = path.read_text(encoding="utf-8")
        for m in JS_CALL.finditer(src):
            key = _unescape(m.group(2))
            found.setdefault(f"{m.group(4)}|{key}" if m.group(4) else key, set()).add(path.name)
        for m in JS_TEMPLATE.finditer(src):
            found.setdefault(m.group(1), set()).add(path.name)
        for m in JS_TERNARY.finditer(src):
            for key in m.groups():
                found.setdefault(_unescape(key), set()).add(path.name)
    for path in sorted(INTEGRATION.glob("*.py")):
        src = path.read_text(encoding="utf-8")
        for m in PY_CALL.finditer(src):
            key = _unescape(m.group(2))
            found.setdefault(f"{m.group(4)}|{key}" if m.group(4) else key, set()).add(path.name)
    return found


def load() -> tuple[dict, dict[str, dict[str, str]], list[str]]:
    errors: list[str] = []
    config = json.loads((LANG_DIR / "languages.json").read_text(encoding="utf-8"))
    files: dict[str, dict[str, str]] = {}
    for code in config.get("languages", {}):
        if code == config.get("base", "de"):
            continue
        path = LANG_DIR / f"{code}.json"
        if not path.exists():
            errors.append(f"{code}: Datei lang/{code}.json fehlt")
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as err:
            errors.append(f"{code}: kein gültiges JSON ({err})")
            continue
        if not isinstance(data, dict):
            errors.append(f"{code}: die Datei muss ein JSON-Objekt sein")
            continue
        for key, value in data.items():
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{code}: leere Übersetzung für „{key}“")
            elif UNSAFE.search(value):
                errors.append(f"{code}: unzulässige Zeichen (< \" ' ` oder javascript:) in „{key}“, typografische Zeichen „“ ’ verwenden")
            elif COMMAND.fullmatch(value):
                errors.append(f"{code}: „{key}“ ist als Befehl an die Handy-App übersetzt")
            elif sorted(NAME.findall(key)) != sorted(NAME.findall(value)):
                errors.append(f"{code}: Platzhalter passen nicht bei „{key}“")
            elif re.search(r"\}\s*\{", key) or len(NAME.findall(key)) > 8:
                errors.append(f"{code}: zu viele Platzhalter oder zwei nur durch Leerzeichen getrennt in „{key}“")
        files[code] = data
    return config, files, errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="exit 1 on errors")
    parser.add_argument("--missing", metavar="CODE", help="list texts missing in this language")
    args = parser.parse_args()

    config, files, errors = load()
    fallback = config.get("fallback", "en")
    used = keys_in_code()

    def has(code: str, key: str) -> bool:
        data = files.get(code, {})
        return key in data or ("|" in key and key.split("|", 1)[1] in data)

    missing_fallback = sorted(k for k in used if not has(fallback, k))
    for key in missing_fallback:
        errors.append(f"{fallback}: fehlt „{key}“ ({', '.join(sorted(used[key]))})")

    if args.missing:
        # ready to paste into lang/<code>.json: German key and the English text as a starting point
        target = args.missing.lower()
        data = files.get(target, {})
        todo = sorted(k for k in set(used) | set(files.get(fallback, {}))
                      if k not in data or not isinstance(data[k], str) or UNSAFE.search(data[k]))
        for key in todo:
            print(f"  {json.dumps(key, ensure_ascii=False)}: {json.dumps(files.get(fallback, {}).get(key, key), ensure_ascii=False)},")
        print(f"{len(todo)} Texte fehlen in {target} oder werden verworfen", file=sys.stderr)
        return 0

    print(f"{len(used)} Texte im Code an den Übersetzer übergeben")
    for code, data in files.items():
        if code == fallback:
            print(f"{code}: {len(data)} Einträge, Pflichtsprache")
            continue
        open_keys = [k for k in files.get(fallback, {}) if k not in data]
        print(f"{code}: {len(data)} Einträge, {len(open_keys)} erscheinen noch auf {fallback}")
    for line in errors:
        print("FEHLER", line)
    return 1 if errors and args.check else 0


if __name__ == "__main__":
    sys.exit(main())
