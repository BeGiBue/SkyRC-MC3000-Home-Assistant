"""Repair stored data on load, so one damaged entry never blocks the rest.

Valid data passes unchanged. Damaged values fall back to their default; whole
entries that cannot be used are returned separately and stay in the store.
"""
from __future__ import annotations

import logging
import math
from typing import Any

from . import rules as r

_LOGGER = logging.getLogger(__name__)


def is_num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def rules(stored: Any) -> dict[str, Any]:
    """Known rules within their safe range; anything else gets the default."""
    out = dict(r.DEFAULT_RULES)
    for key, value in _dict(stored).items():
        if key not in r.DEFAULT_RULES:
            continue
        try:
            out[key] = r.check_rule(key, value)
        except (ValueError, OverflowError):
            _LOGGER.warning("Gespeicherte Regel %s ist ungültig, Standardwert wird verwendet", key)
    return out


def settings(stored: Any, defaults: dict[str, Any]) -> dict[str, Any]:
    out = {**defaults, **_dict(stored)}
    for key, default in defaults.items():
        value = out[key]
        ok = is_num(value) if is_num(default) else isinstance(value, type(default))
        if ok and isinstance(default, list):
            ok = all(isinstance(x, str) for x in value)
        if not ok:
            _LOGGER.warning("Einstellung %s ist beschädigt, Standardwert wird verwendet", key)
            out[key] = default.copy() if isinstance(default, (list, dict)) else default
    care = out.get("care_intervals")
    if care is not None and not (isinstance(care, dict) and all(
            isinstance(row, dict) and all(is_num(v) for v in row.values()) for row in care.values())):
        _LOGGER.warning("Pflegefristen sind beschädigt, Standardwerte werden verwendet")
        out.pop("care_intervals")
    return out


def types(stored: Any) -> tuple[list[dict[str, Any]], list[Any]]:
    """Usable battery types and the rest. Later duplicates count as unusable."""
    good: list[dict[str, Any]] = []
    bad: list[Any] = []
    for entry in stored if isinstance(stored, list) else []:
        try:
            r.validate_types([*good, entry])
            r._model_from(entry)
        except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
            bad.append(entry)
        else:
            good.append(entry)
    return good, bad


def _count(value: Any) -> int:
    return max(0, int(value)) if is_num(value) else 0


def cell(stored: Any) -> dict[str, Any] | None:
    """One battery with every field the integration calculates with checked."""
    if not isinstance(stored, dict) or stored.get("model") not in r.MODELS:
        return None
    c = stored
    model = r.MODELS[c["model"]]
    if not (is_num(c.get("capacity_mah")) and c["capacity_mah"] > 0):
        c["capacity_mah"] = int(c["nominal_mah"]) if is_num(c.get("nominal_mah")) and c["nominal_mah"] > 0 else model.default_mah
    if c.get("nominal_mah") is not None and not (is_num(c["nominal_mah"]) and c["nominal_mah"] > 0):
        c.pop("nominal_mah")
    for key in ("cycles", "charges_since_test", "test_ack_charges"):
        if key in c and not is_num(c[key]):
            c[key] = _count(c[key])
    for key in ("last_charge_ts", "created", "idle_ack", "test_ack"):
        if c.get(key) is not None and not is_num(c[key]):
            c.pop(key)
    if "tests" in c:
        c["tests"] = [t for t in c["tests"] if isinstance(t, dict) and is_num(t.get("ts")) and is_num(t.get("mah"))
                      and isinstance(t.get("conditions", {}), dict)] if isinstance(c["tests"], list) else []
    if "history" in c:
        c["history"] = [h for h in c["history"] if isinstance(h, dict)] if isinstance(c["history"], list) else []
    if "cv_tail_min" in c:
        c["cv_tail_min"] = [v for v in c["cv_tail_min"] if is_num(v)] if isinstance(c["cv_tail_min"], list) else []
    if "ir" in c:
        # keep the positions: the dates in ir_ts belong to them
        c["ir"] = [v if v is None or is_num(v) else None for v in c["ir"]] if isinstance(c["ir"], list) else []
    dates = c.get("ir_ts")
    if dates is not None:
        if isinstance(dates, list):
            # versions without dates (up to 1.4) only added readings, so the newest dates are missing
            n = len(c.get("ir", []))
            known = [v if is_num(v) else None for v in dates[:n]]
            c["ir_ts"] = known + [None] * (n - len(known))
        else:
            c.pop("ir_ts")
    if not isinstance(c.get("note", ""), str):
        c.pop("note")
    return c


def cells(stored: Any) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    good: dict[str, dict[str, Any]] = {}
    bad: dict[str, Any] = {}
    for code, value in _dict(stored).items():
        checked = cell(value)
        if checked is None:
            bad[code] = value
        else:
            good[code] = checked
    return good, bad


def sessions(stored: Any) -> dict[int, dict[str, Any]]:
    out = {}
    for slot, s in _dict(stored).items():
        if (str(slot) in ("0", "1", "2", "3") and isinstance(s, dict) and s.get("model") in r.MODELS
                and s.get("action") in r.ACTION_LABEL and isinstance(s.get("params", {}), dict)
                and is_num(s.get("started", 0))):
            out[int(slot)] = s
        else:
            _LOGGER.warning("Gespeicherter Vorgang in Schacht %s ist beschädigt und wird verworfen", slot)
    return out


def errors(stored: Any) -> list[dict[str, Any]]:
    return [b for b in (stored if isinstance(stored, list) else [])
            if isinstance(b, dict) and type(b.get("id")) is int and isinstance(b.get("text"), str)]
