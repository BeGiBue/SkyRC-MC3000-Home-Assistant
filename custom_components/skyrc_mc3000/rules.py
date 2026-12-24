"""Battery models, profile rules, voltage checks and the start planner.

Pure Python, no Home Assistant imports, so it can be unit tested alone.
"""

from __future__ import annotations

import re
import statistics
from bisect import bisect_left
from dataclasses import dataclass, field
from typing import Any

from .protocol import (
    CYCLE_C_D_C,
    Chem,
    Mode,
    ProfileParams,
    SlotStatus,
)

MAX_CHARGE_MA = 3000
MAX_DISCHARGE_MA = 2000
MIN_MA = 50

# ---------------------------------------------------------------- families

# A family is the charging algorithm the integration reasons about (forecast,
# start checks): Ni = constant current with voltage peak, Li = CC-CV.
FAMILY_NI = "ni"
FAMILY_LI = "li"

ACTION_CHARGE = "charge"
ACTION_FAST = "fast"
ACTION_TURBO = "turbo"
ACTION_STORAGE = "storage"
ACTION_TEST = "test"
ACTION_DISCHARGE = "discharge"
ACTION_CYCLE = "cycle"
ACTION_BREAKIN = "breakin"
# long programs whose last full discharge counts as a capacity test
MEASURING_ACTIONS = (ACTION_CYCLE, ACTION_BREAKIN)

ACTION_LABEL = {
    ACTION_CHARGE: "Schonend laden",
    ACTION_FAST: "Normal laden",
    ACTION_TURBO: "Schnell laden",
    ACTION_STORAGE: "Lagerspannung",
    ACTION_TEST: "Kapazitätstest",
    ACTION_DISCHARGE: "Entladen",
    ACTION_CYCLE: "Zyklus",
    ACTION_BREAKIN: "Break-in",
}
# program order everywhere (choice, settings)
ALL_ACTIONS = tuple(ACTION_LABEL)
# cycle patterns: charger codes for the normal cycle and for break-in
CYCLE_PATTERNS = {0: "C>D", 1: "C>D>C", 2: "D>C", 3: "D>C>D"}
# break-in follows the norm: only the discharge end may be changed per cell
BREAKIN_EDITABLE = ("discharge_cut_mv",)
# NiZn has no storage voltage. The only cycle seen to run with values of ours
# had 1.2 V here (public issue #6), so it stays until 0 has been tried as well.
# That low the charger never recharges by itself.
NIZN_KEEP_MV = 1200
# break-in discharge end: 1.0 V per IEC 61951, adjustable around it
BREAKIN_CUT_MV = 1000
BREAKIN_CUT_RANGE = (900, 1100)
# a charge counts as a charge cycle from this share of the rated capacity
CYCLE_COUNT_SHARE = 0.2
BREAKIN_PATTERNS = {0: "C>D>C", 1: "D>C>D"}

# ---------------------------------------------------------------- chemistries

# A chemistry has its own rule set (keys "<key>_charge_c" …) and limits.
# Defaults and ranges follow the voltage table of the MC3000 manual V1.30;
# "fast" is the manual's highest rapid charge rate (capped by the 3 A of the
# charger and the max current of a battery type). Where the integration is
# stricter than the charger, that is noted.


@dataclass(frozen=True, slots=True)
class Chemistry:
    key: str  # rule prefix, e.g. "li"
    label: str
    family: str
    actions: tuple[str, ...]
    rates: tuple[float, float, float]  # gentle, normal, fast in C
    test_c: float  # discharge in the capacity test
    charge_mv: tuple[int, int, int]  # default, min, max
    discharge_mv: tuple[int, int, int]  # default, min, max (test end)
    voltage_window: tuple[int, int]  # resting voltage before a start
    running_window: tuple[int, int]  # voltage in the first seconds of a run
    weak_pct: int  # below this share of the nominal capacity a cell is weak
    storage_mv: tuple[int, int, int] | None = None  # default, min, max
    term_ma: int | None = None  # CC-CV: minimum stop current
    delta_v: bool = False  # Ni: -dV setting (0 = 0dV)
    nominal_mv: int = 1200
    max_c: float = 1.0  # highest charge rate the rules allow (manual: rapid charge)
    cv_mv: int | None = None  # CC-CV: from here the current falls on purpose
    soft_mv: int | None = None  # charger soft-charges below this (deeply discharged)
    lithium: bool = False  # deep discharge hint, recharge reminder after idle time
    ocv: bool = False  # Li-Ion 4.2 V voltage curve usable for the forecast
    # lowest voltage for a start as a rule of its own: default, min, max. The
    # windows then only say what is usual (other chemistries at that voltage).
    start_mv: tuple[int, int, int] | None = None


CHEMISTRIES: dict[str, Chemistry] = {
    "ni": Chemistry(
        "ni", "NiMH / Eneloop", FAMILY_NI,
        (ACTION_CHARGE, ACTION_FAST, ACTION_TURBO, ACTION_TEST, ACTION_DISCHARGE, ACTION_CYCLE, ACTION_BREAKIN),
        (0.5, 0.75, 1.0), 0.2,
        (1650, 1470, 1800), (1000, 500, 1100),
        (500, 1550), (800, 1850), 75, delta_v=True, nominal_mv=1200,
    ),
    "li": Chemistry(
        "li", "Li-Ion 4,2 V", FAMILY_LI,
        (ACTION_CHARGE, ACTION_FAST, ACTION_TURBO, ACTION_STORAGE, ACTION_TEST, ACTION_DISCHARGE, ACTION_CYCLE),
        (0.3, 0.5, 1.0), 0.2,
        (4200, 4000, 4250), (3000, 2500, 3650),
        (2500, 4250), (2500, 4350), 80,
        storage_mv=(3800, 3650, 4000), term_ma=100, nominal_mv=3700,
        cv_mv=4000, soft_mv=3300, lithium=True, ocv=True,
    ),
    "nicd": Chemistry(
        "nicd", "NiCd", FAMILY_NI,
        (ACTION_CHARGE, ACTION_FAST, ACTION_TURBO, ACTION_TEST, ACTION_DISCHARGE, ACTION_CYCLE, ACTION_BREAKIN),
        (0.5, 0.75, 1.0), 0.2,
        (1650, 1470, 1800), (900, 500, 1100),
        (500, 1550), (800, 1850), 75, delta_v=True, nominal_mv=1200,
    ),
    "nizn": Chemistry(
        "nizn", "NiZn", FAMILY_LI,  # CC-CV like lithium cells
        (ACTION_CHARGE, ACTION_FAST, ACTION_TURBO, ACTION_TEST, ACTION_DISCHARGE, ACTION_CYCLE),
        (0.5, 0.75, 1.0), 0.2,
        (1900, 1850, 1950), (1300, 500, 1500),
        (1300, 1950), (1300, 2000), 75, term_ma=50, nominal_mv=1650, cv_mv=1850,
        start_mv=(1100, 500, 1500),  # data sheets allow a discharge down to 1.1 V (#6)
    ),
    "ram": Chemistry(
        "ram", "RAM (wiederaufladbare Alkali)", FAMILY_LI,  # CC-CV, low rates only
        (ACTION_CHARGE, ACTION_FAST),
        (0.3, 0.5, 0.5), 0.2,
        (1650, 1400, 1700), (900, 500, 1300),
        (900, 1650), (900, 1750), 50, term_ma=50, nominal_mv=1500, max_c=0.5, cv_mv=1600,
    ),
    "lihv": Chemistry(
        "lihv", "Li-Ion 4,35 V (HV)", FAMILY_LI,
        (ACTION_CHARGE, ACTION_FAST, ACTION_TURBO, ACTION_STORAGE, ACTION_TEST, ACTION_DISCHARGE, ACTION_CYCLE),
        (0.3, 0.5, 1.0), 0.2,
        (4350, 4100, 4400), (3300, 2650, 3750),
        (2650, 4400), (2650, 4450), 80,
        storage_mv=(3900, 3750, 4100), term_ma=100, nominal_mv=3800,
        cv_mv=4150, soft_mv=3300, lithium=True,
    ),
    "life": Chemistry(
        "life", "LiFePO4", FAMILY_LI,
        (ACTION_CHARGE, ACTION_FAST, ACTION_TURBO, ACTION_STORAGE, ACTION_TEST, ACTION_DISCHARGE, ACTION_CYCLE),
        (0.5, 1.0, 4.0), 0.5,
        (3600, 3400, 3650), (2400, 2000, 3150),
        (2000, 3650), (2000, 3750), 80,
        storage_mv=(3300, 3150, 3400), term_ma=100, nominal_mv=3300, max_c=4.0,
        cv_mv=3450, lithium=True,
    ),
    "lto": Chemistry(
        "lto", "LTO (Lithiumtitanat)", FAMILY_LI,
        (ACTION_CHARGE, ACTION_FAST, ACTION_TURBO, ACTION_STORAGE, ACTION_TEST, ACTION_DISCHARGE, ACTION_CYCLE),
        (0.5, 1.0, 5.0), 0.5,
        (2850, 2600, 2900), (1800, 1500, 2250),
        (1500, 2900), (1500, 3000), 80,
        storage_mv=(2400, 2250, 2600), term_ma=100, nominal_mv=2400, max_c=5.0,
        cv_mv=2700, lithium=True,
    ),
    "naion": Chemistry(
        "naion", "Na-Ion", FAMILY_LI,
        (ACTION_CHARGE, ACTION_FAST, ACTION_TURBO, ACTION_STORAGE, ACTION_TEST, ACTION_DISCHARGE, ACTION_CYCLE),
        (0.5, 1.0, 5.0), 0.2,
        # manual: storage 3.10 V, no range
        (4000, 3200, 4150), (2000, 1500, 3500),
        (1500, 4100), (1500, 4200), 80,
        storage_mv=(3100, 3100, 3100), term_ma=100, nominal_mv=3000, max_c=5.0,
        cv_mv=3800, lithium=True,
    ),
}

# Charger types a battery type can use: name -> (chemistry, charger code).
CHEM_BY_NAME = {
    "eneloop": ("ni", Chem.ENELOOP),
    "nimh": ("ni", Chem.NIMH),
    "liion": ("li", Chem.LIION),
    "nicd": ("nicd", Chem.NICD),
    "nizn": ("nizn", Chem.NIZN),
    "ram": ("ram", Chem.RAM),
    "lihv": ("lihv", Chem.LIIO435),
    "lifepo4": ("life", Chem.LIFE),
    "lto": ("lto", Chem.LTO),
    "naion": ("naion", Chem.NAION),
}
CHEM_LABEL = {
    "eneloop": "NiMH (Eneloop-Typ)",
    "nimh": "NiMH",
    "liion": "Li-Ion 4,2 V",
    "nicd": "NiCd",
    "nizn": "NiZn",
    "ram": "RAM (wiederaufladbare Alkali)",
    "lihv": "Li-Ion 4,35 V (HV)",
    "lifepo4": "LiFePO4",
    "lto": "LTO (Lithiumtitanat)",
    "naion": "Na-Ion",
}

# Old names, derived from the table (used across the integration).
VOLTAGE_WINDOW = {k: CHEMISTRIES[k].voltage_window for k in (FAMILY_NI, FAMILY_LI)}
RUNNING_WINDOW = {k: CHEMISTRIES[k].running_window for k in (FAMILY_NI, FAMILY_LI)}
FAMILY_LABEL = {FAMILY_NI: "NiMH", FAMILY_LI: "Li-Ion"}


def chemistry_of(model: BatteryModel) -> Chemistry:
    return CHEMISTRIES[model.chemistry]


def actions_for(model: BatteryModel) -> tuple[str, ...]:
    return chemistry_of(model).actions


START_SAG_MV = 200  # allowed below the start voltage once current flows


def start_window(model: BatteryModel, rules: dict[str, Any] | None, running: bool = False) -> tuple[int, int]:
    """Voltages allowed before a start or in the first seconds of a run."""
    c = chemistry_of(model)
    lo, hi = c.running_window if running else c.voltage_window
    if c.start_mv:
        rest = int((rules or {}).get(f"{c.key}_start_mv", c.start_mv[0]))
        # the rule means the resting voltage, under load it drops
        lo = min(rest, lo) - START_SAG_MV if running else rest
    return lo, hi


def voltage_reason(mv: int, model: BatteryModel) -> str:
    """Why a voltage does not fit; for deeply discharged Li-Ion with a hint."""
    text = f"{_v(mv)} passt nicht zu {model.label}"
    if chemistry_of(model).lithium and 0 < mv < chemistry_of(model).voltage_window[0]:
        text += (
            ". Tiefentladen: Der Akku kann beschädigt sein und wird nicht automatisch geladen. "
            "Nur unter Aufsicht direkt am Lader wiederbeleben, sonst aussortieren"
        )
    return text


# Fields a user may override per cell and action.
EDITABLE_FIELDS = (
    "charge_ma",
    "discharge_ma",
    "charge_cut_mv",
    "discharge_cut_mv",
    "keep_mv",
)


@dataclass(frozen=True, slots=True)
class BatteryModel:
    key: str  # sticker prefix, e.g. "AAP"
    label: str
    family: str
    chem: int
    default_mah: int
    numbered: bool = True  # False: only offered via "ohne Nr."
    max_ma: int | None = None  # max charge current from the datasheet
    test_cut_mv: int | None = None  # end voltage of the capacity test
    chemistry: str = "ni"  # key in CHEMISTRIES
    # own programs of the type (F13): function -> {"name", "values"} or {"std": True}
    programs: dict[str, dict[str, Any]] | None = None


# Starting set; the user defines their own in the panel ("Akkutypen").
DEFAULT_TYPES: list[dict[str, Any]] = [
    {"key": "AA", "label": "NiMH AA", "chem": "eneloop", "mah": 1900},
    {"key": "AAP", "label": "NiMH AA hohe Kapazität", "chem": "eneloop", "mah": 2450},
    {"key": "AAA", "label": "NiMH AAA", "chem": "eneloop", "mah": 750},
    {"key": "AAAP", "label": "NiMH AAA hohe Kapazität", "chem": "eneloop", "mah": 900},
    # 1.5 A: below the max charge current of common high-capacity cells
    # (Panasonic NCR18650B 1.625 A, Molicel M35A 1.7 A, Samsung 35E 2 A)
    {"key": "18", "label": "18650 Li-Ion", "chem": "liion", "mah": 3000, "max_ma": 1500},
    {"key": "21", "label": "21700 Li-Ion", "chem": "liion", "mah": 5000, "max_ma": 3000},
]


def test_cut_range(chem_name: str) -> tuple[int, int]:
    c = CHEMISTRIES[CHEM_BY_NAME[chem_name][0]]
    return c.discharge_mv[1], c.discharge_mv[2]


KEY_RE = re.compile(r"^[A-Za-z0-9]{1,12}$")

MODELS: dict[str, BatteryModel] = {}


def _model_from(t: dict[str, Any]) -> BatteryModel:
    key, chem = CHEM_BY_NAME[t["chem"]]
    return BatteryModel(
        str(t["key"]),
        str(t["label"]),
        CHEMISTRIES[key].family,
        chem,
        int(t["mah"]),
        bool(t.get("numbered", True)),
        int(t["max_ma"]) if t.get("max_ma") else None,
        int(t["test_cut_mv"]) if t.get("test_cut_mv") else None,
        key,
        t.get("programs") or None,
    )


def validate_types(types: list[dict[str, Any]]) -> None:
    """Raise ValueError (German) if the type list cannot be used."""
    keys: list[str] = []
    for t in types:
        key = str(t.get("key", "")).strip()
        if not KEY_RE.match(key):
            raise ValueError(f"Kürzel „{key}“: nur Buchstaben und Ziffern, höchstens 12 Zeichen")
        if key[0].isdigit() and not key.isdigit():
            raise ValueError(f"Kürzel „{key}“ muss mit einem Buchstaben beginnen oder nur aus Ziffern bestehen")
        if not str(t.get("label", "")).strip():
            raise ValueError(f"{key}: Bezeichnung fehlt")
        if t.get("chem") not in CHEM_BY_NAME:
            raise ValueError(f"{key}: unbekannte Akkuchemie")
        if t.get("max_ma") and not MIN_MA <= int(t["max_ma"]) <= 20000:
            raise ValueError(f"{key}: max. Ladestrom muss zwischen 50 und 20000 mA liegen")
        if t.get("test_cut_mv"):
            lo, hi = test_cut_range(t["chem"])
            if not lo <= int(t["test_cut_mv"]) <= hi:
                raise ValueError(f"{key}: Testende muss zwischen {lo} und {hi} mV liegen")
        if not 100 <= int(t.get("mah", 0)) <= 10000:
            raise ValueError(f"{key}: Kapazität muss zwischen 100 und 10000 mAh liegen")
        if key.lower() in (k.lower() for k in keys):
            raise ValueError(f"Kürzel „{key}“ gibt es doppelt")
        keys.append(key)
    # "AB" and "AB1" would make "AB123" ambiguous
    for a in keys:
        for b in keys:
            if a != b and b.lower().startswith(a.lower()) and b[len(a):].isdigit():
                raise ValueError(f"„{b}“ beginnt mit „{a}“ und dann Ziffern, das wäre mehrdeutig")


def set_models(types: list[dict[str, Any]]) -> None:
    validate_types(types)
    MODELS.clear()
    for t in types:
        m = _model_from(t)
        MODELS[m.key] = m


set_models(DEFAULT_TYPES)


def _chem_rules(c: Chemistry) -> tuple[dict[str, Any], dict[str, tuple[float, float]]]:
    """Rule defaults and ranges of one chemistry."""
    k = c.key
    d: dict[str, Any] = {
        f"{k}_charge_c": c.rates[0], f"{k}_fast_c": c.rates[1], f"{k}_turbo_c": c.rates[2],
        f"{k}_test_c": c.test_c,
        f"{k}_charge_cut_mv": c.charge_mv[0], f"{k}_discharge_cut_mv": c.discharge_mv[0],
    }
    rg: dict[str, tuple[float, float]] = {
        f"{k}_charge_c": (0.1, c.max_c), f"{k}_fast_c": (0.1, c.max_c), f"{k}_turbo_c": (0.1, c.max_c),
        f"{k}_test_c": (0.1, 0.5),
        f"{k}_charge_cut_mv": c.charge_mv[1:], f"{k}_discharge_cut_mv": c.discharge_mv[1:],
    }
    if c.storage_mv:
        d[f"{k}_storage_mv"] = c.storage_mv[0]
        rg[f"{k}_storage_mv"] = c.storage_mv[1:]
    if c.start_mv:
        d[f"{k}_start_mv"] = c.start_mv[0]
        rg[f"{k}_start_mv"] = c.start_mv[1:]
    if c.term_ma is not None:
        d[f"{k}_term_ma"] = c.term_ma
        rg[f"{k}_term_ma"] = (50, 500)
    if c.delta_v:
        d[f"{k}_delta_v_mv"] = 0  # manual: 0dV as the default, -dV only to top off
        rg[f"{k}_delta_v_mv"] = (0, 20)
    d[f"weak_{k}_pct"] = c.weak_pct
    rg[f"weak_{k}_pct"] = (10, 100)
    return d, rg


# Default rule settings, editable in the panel ("Programme & Regeln"):
# one set per chemistry plus general ones.
DEFAULT_RULES: dict[str, Any] = {}
RULE_RANGES: dict[str, tuple[float, float]] = {}
for _c in CHEMISTRIES.values():
    _d, _rg = _chem_rules(_c)
    DEFAULT_RULES.update(_d)
    RULE_RANGES.update(_rg)
DEFAULT_RULES.update({
    "temp_cut_c": 45,
    "capacity_cut_factor": 1.2,
    "test_rest_min": 60,
    "time_limit_factor": 1.5,
    "weak_ir_rise_pct": 50,
    "weak_ir_type_pct": 50,
    "weak_ir_type_hits": 2,
    "cycle_count": 3,
    "cycle_mode": 1,  # C>D>C
    "breakin_mode": 1,  # D>C>D per IEC 61951 (manual V1.30), ends empty
})
RULE_RANGES.update({
    "temp_cut_c": (20, 50), "capacity_cut_factor": (1.0, 1.5), "test_rest_min": (0, 120),
    "time_limit_factor": (1.1, 3.0),
    "weak_ir_rise_pct": (10, 500), "weak_ir_type_pct": (10, 500), "weak_ir_type_hits": (1, 3),
    "cycle_count": (1, 99), "cycle_mode": (0, 3), "breakin_mode": (0, 1),
})

# Rule fields of a chemistry with their German labels, for the panel.
RULE_FIELD_LABELS = {
    "charge_c": "Schonend laden (C)",
    "fast_c": "Normal laden (C)",
    "turbo_c": "Schnell laden (C)",
    "term_ma": "Ladeschluss-Strom mindestens (mA, sonst 10 %)",
    "test_c": "Test-Entladen (C)",
    "charge_cut_mv": "Ladeschluss (mV)",
    "discharge_cut_mv": "Testende, falls beim Typ leer (mV)",
    "storage_mv": "Lagerspannung (mV)",
    "delta_v_mv": "−ΔV (mV, 0 = 0dV)",
    "start_mv": "Start ab Akkuspannung (mV)",
}


# Fields of an own program per function (F13). Each maps to the rule key
# compute_params reads; currents are C rates of the cell's capacity.
PROGRAM_FIELD_LABELS = {
    "rate_c": "Ladestrom (C)",
    "test_c": "Entladestrom (C)",
    "charge_cut_mv": "Ladeschluss (mV)",
    "discharge_cut_mv": "Entladeschluss (mV)",
    "storage_mv": "Lagerspannung (mV)",
    "term_ma": "Ladeschluss-Strom (mA)",
    "delta_v_mv": "−ΔV (mV, 0 = 0dV)",
    "rest_min": "Pause zwischen den Schritten (min)",
    "cycle_mode": "Ablauf",
    "cycle_count": "Anzahl Zyklen",
    "breakin_mode": "Ablauf",
}
_CHARGE_FIELDS = ("rate_c", "charge_cut_mv", "term_ma", "delta_v_mv")
PROGRAM_FIELDS = {
    ACTION_CHARGE: _CHARGE_FIELDS,
    ACTION_FAST: _CHARGE_FIELDS,
    ACTION_TURBO: _CHARGE_FIELDS,
    ACTION_STORAGE: ("rate_c", "test_c", "storage_mv"),
    ACTION_TEST: ("rate_c", "test_c", "charge_cut_mv", "discharge_cut_mv", "rest_min", "term_ma", "delta_v_mv"),
    ACTION_DISCHARGE: ("test_c", "discharge_cut_mv"),
    ACTION_CYCLE: ("rate_c", "test_c", "charge_cut_mv", "discharge_cut_mv", "rest_min", "cycle_mode", "cycle_count",
                   "term_ma", "delta_v_mv"),
    ACTION_BREAKIN: ("discharge_cut_mv", "breakin_mode"),  # currents fixed by the norm
}


def _program_rule_key(chem: str, action: str, field: str) -> str:
    rate = {ACTION_FAST: "fast", ACTION_TURBO: "turbo"}.get(action, "charge")
    return {
        "rate_c": f"{chem}_{rate}_c", "test_c": f"{chem}_test_c",
        "charge_cut_mv": f"{chem}_charge_cut_mv", "discharge_cut_mv": f"{chem}_discharge_cut_mv",
        "storage_mv": f"{chem}_storage_mv", "term_ma": f"{chem}_term_ma", "delta_v_mv": f"{chem}_delta_v_mv",
        "rest_min": "test_rest_min", "cycle_mode": "cycle_mode", "cycle_count": "cycle_count",
        "breakin_mode": "breakin_mode",
    }[field]


def program_fields(model: BatteryModel, action: str) -> list[dict[str, Any]]:
    """Fields of an own program for this type and function, with ranges."""
    out = []
    for f in PROGRAM_FIELDS.get(action, ()):
        key = _program_rule_key(model.chemistry, action, f)
        if key not in DEFAULT_RULES:
            continue  # e.g. no storage voltage or -dV for this chemistry
        lo, hi = RULE_RANGES[key]
        if f == "discharge_cut_mv":
            lo, hi = CHEMISTRIES[model.chemistry].discharge_mv[1:]
            if action == ACTION_BREAKIN:
                lo, hi = BREAKIN_CUT_RANGE  # around the norm's 1.0 V
            if model.test_cut_mv:
                lo = max(lo, int(model.test_cut_mv))  # the type's test end is a hard limit
                hi = max(hi, lo)
        out.append({"key": f, "label": PROGRAM_FIELD_LABELS[f], "min": lo, "max": hi})
    return out


def program_template(model: BatteryModel, action: str, rules: dict[str, Any] | None = None) -> dict[str, Any]:
    """Values of the standard program, copied when an own program is created."""
    r = {**DEFAULT_RULES, **(rules or {})}
    vals = {}
    for f in program_fields(model, action):
        vals[f["key"]] = r[_program_rule_key(model.chemistry, action, f["key"])]
    if "term_ma" in vals:
        try:
            vals["term_ma"] = compute_params(model, model.default_mah, action, r).charge_term_ma
        except ValueError:
            pass  # keep the rule value
    if "discharge_cut_mv" in vals:
        if action == ACTION_BREAKIN:
            vals["discharge_cut_mv"] = max(BREAKIN_CUT_MV, int(model.test_cut_mv or 0))
        else:  # copy what the standard program sends: the type's test end first
            vals["discharge_cut_mv"] = int(model.test_cut_mv or vals["discharge_cut_mv"])
    return vals


# break-in needs 0.1 C charge current: below this capacity the charger's
# 50 mA minimum would exceed the norm
BREAKIN_MIN_MAH = 500


def breakin_possible(model: BatteryModel, capacity_mah: int | None = None) -> str:
    """Empty if break-in per IEC 61951 is possible, else the reason (German)."""
    cap = int(capacity_mah or model.default_mah)
    if cap < BREAKIN_MIN_MAH:
        return f"Break-in erst ab {BREAKIN_MIN_MAH} mAh Nennkapazität: darunter kann der Lader 0,1 C nicht einhalten"
    if model.max_ma and int(model.max_ma) < cap // 10:
        return "Break-in braucht 0,1 C Ladestrom, der max. Ladestrom des Akkutyps liegt darunter"
    return ""


def programs_for(model: BatteryModel, own: bool = True) -> tuple[str, ...]:
    """Functions offered for a type. Without own programs (or without a
    battery number, own=False) the chemistry's standard programs apply."""
    std = actions_for(model)
    if ACTION_BREAKIN in std and breakin_possible(model):
        std = tuple(a for a in std if a != ACTION_BREAKIN)
    progs = model.programs or {}
    if not own or not any("values" in v for v in progs.values()):
        return std
    return tuple(a for a in std if a in progs)


def programs_for_cell(model: BatteryModel, nominal_mah: int | None) -> tuple[str, ...]:
    """Programs a numbered battery can start: break-in also needs its own
    rated capacity to fit (the start refuses it otherwise)."""
    progs = programs_for(model)
    if ACTION_BREAKIN in progs and breakin_possible(model, nominal_mah or None):
        progs = tuple(a for a in progs if a != ACTION_BREAKIN)
    return progs


def program_label(model: BatteryModel, action: str, own: bool = True) -> str:
    entry = (model.programs or {}).get(action) if own else None
    if entry and "values" in entry and str(entry.get("name", "")).strip():
        return str(entry["name"]).strip()
    return ACTION_LABEL[action]


def own_program(model: BatteryModel, action: str) -> dict[str, Any] | None:
    entry = (model.programs or {}).get(action)
    return entry.get("values") if entry and "values" in entry else None


def validate_programs(model: BatteryModel, programs: dict[str, Any]) -> dict[str, Any]:
    """Clean and range-check the programs of one type; ValueError (German)."""
    clean: dict[str, Any] = {}
    for action, entry in (programs or {}).items():
        if action not in actions_for(model):
            raise ValueError(f"{model.key}: {ACTION_LABEL.get(action, action)} gibt es für diese Akkuchemie nicht")
        if action == ACTION_BREAKIN and breakin_possible(model):
            continue  # not offered for this type (capacity or current limit)
        if not isinstance(entry, dict):
            raise ValueError(f"{model.key}: ungültiges Programm")
        if entry.get("std"):
            clean[action] = {"std": True}
            continue
        name = str(entry.get("name", "")).strip()
        if not name:
            raise ValueError(f"{model.key}: eigenes Programm für {ACTION_LABEL[action]} braucht einen Namen")
        if len(name) > 40:
            raise ValueError(f"{model.key}: Programmname „{name}“ ist zu lang (höchstens 40 Zeichen)")
        vals = {}
        for f in program_fields(model, action):
            v = (entry.get("values") or {}).get(f["key"])
            if v in (None, ""):
                raise ValueError(f"{model.key} · {name}: {f['label']} fehlt")
            try:
                v = float(v) if f["key"].endswith("_c") else int(round(float(v)))
            except (TypeError, ValueError) as err:
                raise ValueError(f"{model.key} · {name}: {f['label']} ist keine Zahl") from err
            if not f["min"] <= v <= f["max"]:
                de = lambda x: f"{x:g}".replace(".", ",")  # noqa: E731 - German decimals
                raise ValueError(f"{model.key} · {name}: {f['label']} muss zwischen {de(f['min'])} und {de(f['max'])} liegen")
            vals[f["key"]] = v
        clean[action] = {"name": name, "values": vals}
    names = [e["name"].lower() for e in clean.values() if "name" in e]
    if len(names) != len(set(names)):
        raise ValueError(f"{model.key}: zwei eigene Programme haben denselben Namen")
    return clean


def program_params(
    model: BatteryModel,
    capacity_mah: int,
    action: str,
    rules: dict[str, Any] | None = None,
    *,
    own: bool = True,
    nominal_mah: int | None = None,
) -> ProfileParams:
    """Parameters of the program a battery gets: its type's own program for
    this function if there is one, else the chemistry's standard program."""
    if action not in programs_for(model, own):
        raise ValueError(f"{ACTION_LABEL.get(action, action)} ist für {model.label} nicht vorgesehen")
    vals = own_program(model, action) if own else None
    merged = dict(rules or {})
    overrides = None
    term = None
    if vals:
        for f, v in vals.items():
            if f == "term_ma":
                term = int(v)  # sent as entered, not a lower bound
            elif f == "discharge_cut_mv":
                overrides = {"discharge_cut_mv": int(v)}  # beats the type's test end
            else:
                merged[_program_rule_key(model.chemistry, action, f)] = v
    cap = capacity_for(action, capacity_mah, nominal_mah)
    if overrides and model.test_cut_mv and overrides["discharge_cut_mv"] < int(model.test_cut_mv):
        # the type's test end is a hard limit for own programs
        overrides["discharge_cut_mv"] = int(model.test_cut_mv)
    if overrides and action == ACTION_BREAKIN:
        lo, hi = BREAKIN_CUT_RANGE
        overrides["discharge_cut_mv"] = max(min(overrides["discharge_cut_mv"], hi), lo, int(model.test_cut_mv or 0))
    return compute_params(model, cap, action, merged, overrides, term_ma=term)


def chemistries_view() -> list[dict[str, Any]]:
    """Chemistries with their rule fields (key, label, range) for the panel."""
    out = []
    for c in CHEMISTRIES.values():
        fields = []
        for name, label in RULE_FIELD_LABELS.items():
            key = f"{c.key}_{name}"
            if key in DEFAULT_RULES:
                fields.append({"key": key, "label": label, "min": RULE_RANGES[key][0], "max": RULE_RANGES[key][1]})
        out.append({
            "key": c.key, "label": c.label, "family": c.family, "fields": fields,
            "weak_key": f"weak_{c.key}_pct",
            "actions": [{"key": a, "label": ACTION_LABEL[a]} for a in c.actions],
        })
    return out


def check_rule(key: str, value: Any) -> float | int:
    """Convert and range-check one rule value; ValueError (German) if not ok."""
    if key not in DEFAULT_RULES:
        raise ValueError(f"Unbekannte Regel {key}")
    try:
        v = type(DEFAULT_RULES[key])(value)
    except (OverflowError, TypeError, ValueError) as err:
        raise ValueError(f"{key}: keine Zahl") from err
    lo, hi = RULE_RANGES[key]
    if not lo <= v <= hi:
        raise ValueError(f"{key}: {v} liegt nicht zwischen {lo:g} und {hi:g}")
    return v


def _round_ma(value: float, maximum: int) -> int:
    v = int(round(value / 50.0) * 50)
    return max(MIN_MA, min(maximum, v))


def compute_params(
    model: BatteryModel,
    capacity_mah: int,
    action: str,
    rules: dict[str, Any] | None = None,
    overrides: dict[str, int] | None = None,
    term_ma: int | None = None,
) -> ProfileParams:
    """Profile parameters for one cell and action, overrides applied last."""
    r = {**DEFAULT_RULES, **(rules or {})}
    if action not in actions_for(model):
        raise ValueError(f"Aktion {action} gibt es für {model.label} nicht")
    ck = model.chemistry
    cap = int(capacity_mah)
    cap_cut = int(cap * float(r["capacity_cut_factor"]))
    temp = int(r["temp_cut_c"])
    max_charge = min(MAX_CHARGE_MA, model.max_ma or MAX_CHARGE_MA)
    rate_key = {ACTION_FAST: "fast", ACTION_TURBO: "turbo"}.get(action, "charge")

    if model.family == FAMILY_NI:
        charge = _round_ma(cap * r[f"{ck}_{rate_key}_c"], max_charge)
        dis = _round_ma(cap * r[f"{ck}_test_c"], MAX_DISCHARGE_MA)
        p = ProfileParams(
            chem=model.chem,
            mode=Mode.CHARGE,
            capacity_mah=cap_cut,
            charge_ma=charge,
            discharge_ma=dis,
            charge_cut_mv=int(r[f"{ck}_charge_cut_mv"]),
            discharge_cut_mv=model.test_cut_mv or int(r[f"{ck}_discharge_cut_mv"]),
            charge_term_ma=50,
            discharge_term_ma=dis,
            delta_v_mv=int(r.get(f"{ck}_delta_v_mv", 0)),
            trickle_ma=0,  # Panasonic: no trickle charging for NiMH
            keep_mv=1000,
            temp_cut_c=temp,
        )
    elif model.family == FAMILY_LI:
        charge = _round_ma(cap * r[f"{ck}_{rate_key}_c"], max_charge)
        dis = _round_ma(cap * r[f"{ck}_test_c"], MAX_DISCHARGE_MA)
        p = ProfileParams(
            chem=model.chem,
            mode=Mode.CHARGE,
            capacity_mah=cap_cut,
            charge_ma=charge,
            discharge_ma=dis,
            charge_cut_mv=int(r[f"{ck}_charge_cut_mv"]),
            discharge_cut_mv=model.test_cut_mv or int(r[f"{ck}_discharge_cut_mv"]),
            # manual V1.20: 10 % of the charge current; never below the
            # datasheet cut-off (Samsung 30Q: 100 mA)
            charge_term_ma=max(int(r.get(f"{ck}_term_ma", 100)), charge // 10),
            discharge_term_ma=dis,
            keep_mv=int(r.get(f"{ck}_storage_mv", NIZN_KEEP_MV if ck == "nizn" else 0)),
            temp_cut_c=temp,
        )

    if action == ACTION_STORAGE:
        p.mode = Mode.STORAGE
    elif action == ACTION_DISCHARGE:
        # one discharge with the test current down to the test end voltage
        p.mode = Mode.DISCHARGE
    elif action == ACTION_CYCLE:
        # repeated charge and discharge (pattern and count in the rules)
        p.mode = Mode.CYCLE
        p.cycle_mode = int(r["cycle_mode"])
        p.cycle_count = int(r["cycle_count"])
        p.charge_rest_min = int(r["test_rest_min"])
        p.discharge_rest_min = int(r["test_rest_min"])
    elif action == ACTION_BREAKIN:
        # IEC 61951 break-in (manual: NiMH/NiCd/Eneloop): 0.1 C charge for
        # 16 h by timer, 0.2 C discharge to 1.0 V; the capacity field holds
        # the nominal capacity, the time limit stays off.
        p.mode = Mode.STORAGE  # mode 2 means break-in for nickel cells
        p.cycle_mode = int(r["breakin_mode"])
        p.cycle_count = 1
        p.capacity_mah = cap
        p.charge_ma = max(MIN_MA, cap // 10)
        p.discharge_ma = max(MIN_MA, min(MAX_DISCHARGE_MA, cap // 5))
        p.discharge_cut_mv = max(BREAKIN_CUT_MV, int(model.test_cut_mv or 0))
        p.charge_rest_min = 60
        p.discharge_rest_min = 60
    elif action == ACTION_TEST:
        # charge, discharge, charge again: ends with a full battery. The
        # manual (V1.20) recommends Refresh for NiMH capacity analysis; it
        # is "practically the same as Cycle with C>D>C and N=1".
        p.mode = Mode.REFRESH if model.family == FAMILY_NI else Mode.CYCLE
        p.cycle_mode = CYCLE_C_D_C
        p.cycle_count = 1
        # the manual's only preset: identical 60 min rest between routines
        p.charge_rest_min = int(r["test_rest_min"])
        p.discharge_rest_min = int(r["test_rest_min"])
        # The SkyRC app sets the charge stop current to the charge current
        # in refresh and cycle mode. For NiMH it is unused (the end is found
        # by voltage); Li-Ion keeps the normal 10 % so the cell gets full and
        # the measured capacity is not ~10 % short.
        # (set after the overrides below)

    for k, v in (overrides or {}).items():
        if action == ACTION_BREAKIN and k not in BREAKIN_EDITABLE:
            continue  # currents fixed by IEC 61951
        if k in EDITABLE_FIELDS and v is not None:
            setattr(p, k, int(v))
    # stop current follows the (possibly overridden) charge current
    if model.family == FAMILY_LI and term_ma:
        # own program (F13): the entered stop current is sent as is
        p.charge_term_ma = min(int(term_ma), max(MIN_MA // 2, p.charge_ma // 2))
    elif model.family == FAMILY_LI:
        p.charge_term_ma = min(max(int(r.get(f"{ck}_term_ma", 100)), p.charge_ma // 10), max(MIN_MA // 2, p.charge_ma // 2))
    elif action == ACTION_TEST:
        p.charge_term_ma = p.charge_ma  # as the SkyRC app; unused for NiMH
    else:
        p.charge_term_ma = min(p.charge_term_ma, max(1, p.charge_ma // 2))
    p.discharge_term_ma = p.discharge_ma
    validate_params(model, p)  # first, so no division by a zero current below
    p.time_limit_min = (
        0 if action == ACTION_BREAKIN else time_limit(p, action, cap, float(r["time_limit_factor"]))
    )
    validate_params(model, p)
    if action == ACTION_STORAGE:
        # SkyRC's own programs send the storage voltage as the charge end
        # voltage. Checked above against the narrower storage range.
        p.charge_cut_mv = p.keep_mv
        p.discharge_cut_mv = min(p.discharge_cut_mv, p.keep_mv)  # own test end above it
    return p


MAX_TIME_LIMIT_MIN = 1440  # the MC3000 caps CUT TIME at one day


def cycle_steps(mode: int, count: int) -> list[str]:
    """Routines the charger runs for a cycle pattern and count."""
    first = CYCLE_PATTERNS.get(mode, "C>D>C").split(">")
    n = len(first) + 2 * (max(1, int(count)) - 1)
    return [first[i % 2] for i in range(n)]  # patterns always alternate


def capacity_for(action: str, capacity_mah: int, nominal_mah: int | None) -> int:
    """Capacity the currents are computed from: break-in uses the rated one."""
    if action == ACTION_BREAKIN and nominal_mah:
        return int(nominal_mah)
    return int(capacity_mah)


def charge_cycles(action: str, params: dict[str, Any], charged_mah: int, nominal_mah: int) -> int:
    """Charge cycles one finished run adds to the counter.

    A charge counts from CYCLE_COUNT_SHARE of the rated capacity. In cycle
    programs every charge after a discharge is a full recharge and counts;
    the first charge only tops up an unknown state and is left out.
    """
    if action == ACTION_DISCHARGE:
        return 0
    if action == ACTION_CYCLE:
        steps = cycle_steps(int(params.get("cycle_mode", 1)), int(params.get("cycle_count", 1)))
    elif action == ACTION_BREAKIN:
        steps = BREAKIN_PATTERNS.get(int(params.get("cycle_mode", 1)), "D>C>D").split(">")
    elif action == ACTION_TEST:
        steps = ["C", "D", "C"]
    else:
        return 1 if charged_mah >= CYCLE_COUNT_SHARE * max(1, nominal_mah) else 0
    return sum(1 for i, x in enumerate(steps) if x == "C" and i > 0)


# F14: only the three charge programs and the test in front, the rest behind "•••"
DEFAULT_HIDDEN = (ACTION_STORAGE, ACTION_DISCHARGE, ACTION_CYCLE, ACTION_BREAKIN)


def program_order(chemistry: str, settings: dict[str, Any] | None) -> tuple[list[str], set[str]]:
    """Order and hidden set of the programs of one chemistry (F14)."""
    std = list(CHEMISTRIES[chemistry].actions)
    cfg = ((settings or {}).get("program_order") or {}).get(chemistry) or {}
    order = [a for a in cfg.get("order", []) if a in std]
    order += [a for a in std if a not in order]  # new programs go to the end
    hidden = set(cfg["hidden"]) & set(std) if "hidden" in cfg else set(DEFAULT_HIDDEN) & set(std)
    return order, hidden


def check_program_order(value: Any) -> dict[str, Any]:
    """Validate the F14 setting; ValueError (German)."""
    if not isinstance(value, dict):
        raise ValueError("Programmreihenfolge: ungültig")
    out = {}
    for chem, cfg in value.items():
        if chem not in CHEMISTRIES or not isinstance(cfg, dict):
            raise ValueError("Programmreihenfolge: unbekannte Akkuchemie")
        std = CHEMISTRIES[chem].actions
        if not all(isinstance(cfg.get(k, []), list) for k in ("order", "hidden")):
            raise ValueError("Programmreihenfolge: ungültige Liste")
        order = list(dict.fromkeys(a for a in cfg.get("order", []) if a in std))  # no duplicates
        hidden = list(dict.fromkeys(a for a in cfg.get("hidden", []) if a in std))
        if set(std) <= set(hidden):
            raise ValueError(f"{CHEMISTRIES[chem].label}: mindestens ein Programm muss direkt sichtbar bleiben")
        out[chem] = {"order": order, "hidden": hidden}
    return out


def program_steps(action: str, params: dict[str, Any]) -> list[str]:
    """Charges and discharges of a measuring program in their order."""
    if action == ACTION_TEST:
        return ["C", "D", "C"]
    mode = int(params.get("cycle_mode", 1))
    if action == ACTION_CYCLE:
        return cycle_steps(mode, int(params.get("cycle_count", 1)))
    if action == ACTION_BREAKIN:
        return BREAKIN_PATTERNS.get(mode, "C>D>C").split(">")
    return []


def measures(action: str, params: dict[str, Any]) -> bool:
    """True if the run has a discharge after a charge, so it measures the capacity."""
    steps = program_steps(action, params)
    return "C" in steps and "D" in steps[steps.index("C"):]


def ends_empty(action: str, params: dict[str, Any]) -> bool:
    """True if the run's last routine is a discharge (cell left empty)."""
    if action == ACTION_DISCHARGE:
        return True
    mode = int(params.get("cycle_mode", 1))
    if action == ACTION_CYCLE:
        return cycle_steps(mode, int(params.get("cycle_count", 1)))[-1] == "D"
    if action == ACTION_BREAKIN:
        return BREAKIN_PATTERNS.get(mode, "C>D>C").endswith("D")
    return False


def time_limit(p: ProfileParams, action: str, cap: int, factor: float) -> int:
    """Safety timer (CUT TIME) in minutes, 0 = off.

    Expected duration times `factor` plus 30 min. The MC3000 manual says
    CUT TIME counts the total program time and is limited to one day, so a
    capacity test that would need longer runs without timer (capacity and
    temperature cut-offs still apply).
    """
    charge_min = cap / p.charge_ma * 60
    dis_min = cap / p.discharge_ma * 60
    if action == ACTION_TEST:
        expected = 2 * charge_min + dis_min + p.charge_rest_min + p.discharge_rest_min
    elif action == ACTION_CYCLE:
        # manual V1.30: for N > 1 the pattern continues alternating,
        # "C>D>C, N=2" runs C>D>C>D>C
        steps = cycle_steps(p.cycle_mode, p.cycle_count)
        rests = sum(p.charge_rest_min if x == "C" else p.discharge_rest_min for x in steps[:-1])
        expected = steps.count("C") * charge_min + steps.count("D") * dis_min + rests
    elif action == ACTION_DISCHARGE:
        expected = dis_min
    elif action == ACTION_STORAGE:
        expected = max(charge_min, dis_min)
    else:
        expected = charge_min
    minutes = int(expected * factor + 30 + 0.999)
    if minutes <= MAX_TIME_LIMIT_MIN:
        return minutes
    # Too long for the charger's one-day timer: a plain charge keeps the
    # maximum, test and cycle (which must not be cut short) run without.
    return 0 if action in (ACTION_TEST, ACTION_CYCLE) else MAX_TIME_LIMIT_MIN


def validate_params(model: BatteryModel, p: ProfileParams) -> None:
    """Hard limits. Raises ValueError with a German message."""
    if not MIN_MA <= p.charge_ma <= MAX_CHARGE_MA:
        raise ValueError(f"Ladestrom {p.charge_ma} mA außerhalb 50–3000 mA")
    if not 0 <= p.time_limit_min <= MAX_TIME_LIMIT_MIN:
        raise ValueError("Zeitlimit muss zwischen 0 und 1440 Minuten liegen")
    if not MIN_MA <= p.discharge_ma <= MAX_DISCHARGE_MA:
        raise ValueError(f"Entladestrom {p.discharge_ma} mA außerhalb 50–2000 mA")
    c = CHEMISTRIES.get(model.chemistry)
    if c is None:
        raise ValueError(f"Unbekannte Akkuchemie für {model.label}")
    name = c.label
    if not c.charge_mv[1] <= p.charge_cut_mv <= c.charge_mv[2]:
        raise ValueError(f"{name}: Ladeschluss muss zwischen {_v(c.charge_mv[1])} und {_v(c.charge_mv[2])} liegen")
    if not c.discharge_mv[1] <= p.discharge_cut_mv <= c.discharge_mv[2]:
        raise ValueError(f"{name}: Entladeschluss muss zwischen {_v(c.discharge_mv[1])} und {_v(c.discharge_mv[2])} liegen")
    if c.storage_mv and not c.storage_mv[1] <= p.keep_mv <= c.storage_mv[2]:
        raise ValueError(f"Lagerspannung muss zwischen {_v(c.storage_mv[1])} und {_v(c.storage_mv[2])} liegen")
    if p.charge_ma > p.capacity_mah * c.max_c:
        raise ValueError(f"{name}: Ladestrom über {c.max_c * 1.2:g} C".replace(".", ","))
    # the datasheet limit of the type also binds manual values
    if model.max_ma and p.charge_ma > model.max_ma:
        raise ValueError(f"Ladestrom {p.charge_ma} mA über dem Maximum von {model.label} ({model.max_ma} mA)")
    if model.family == FAMILY_LI and not 0 < p.charge_term_ma < p.charge_ma:
        raise ValueError("Abschaltstrom muss unter dem Ladestrom liegen")
    if not 0 < p.capacity_mah <= 0xFFFF:
        raise ValueError("Kapazitätsgrenze außerhalb des gültigen Bereichs")
    lo, hi = RULE_RANGES["temp_cut_c"]
    if not lo <= p.temp_cut_c <= hi:
        raise ValueError(f"Temperaturabschaltung muss zwischen {lo} und {hi} °C liegen")
    if not (0 <= p.delta_v_mv <= 20 and 1 <= p.cycle_count <= 99 and 0 <= p.cycle_mode <= 3
            and 0 <= p.charge_rest_min <= 240 and 0 <= p.discharge_rest_min <= 240):
        raise ValueError("Programmwert außerhalb des gültigen Bereichs")


def params_summary(p: ProfileParams, action: str) -> str:
    def a(ma: int) -> str:
        return f"{ma / 1000:.2f}".replace(".", ",") + " A"

    def v(mv: int) -> str:
        return f"{mv / 1000:.2f}".replace(".", ",") + " V"

    if action == ACTION_TEST:
        return f"{a(p.charge_ma)} laden, {a(p.discharge_ma)} entladen bis {v(p.discharge_cut_mv)}"
    if action == ACTION_STORAGE:
        return f"auf {v(p.keep_mv)}"
    no_limit = ", ohne Zeitlimit" if not p.time_limit_min else ""
    if action == ACTION_DISCHARGE:
        return f"{a(p.discharge_ma)} entladen bis {v(p.discharge_cut_mv)}"
    if action == ACTION_CYCLE:
        return (f"{CYCLE_PATTERNS.get(p.cycle_mode, '?')} × {p.cycle_count}: "
                f"{a(p.charge_ma)} laden, {a(p.discharge_ma)} entladen bis {v(p.discharge_cut_mv)}{no_limit}")
    if action == ACTION_BREAKIN:
        pattern = BREAKIN_PATTERNS.get(p.cycle_mode, "?")
        hours = 28 if pattern == "D>C>D" else 39  # manual V1.30
        kind = "nach Norm" if pattern == "D>C>D" else "Formierladung"
        return (f"{pattern} {kind}: {a(p.charge_ma)} 16 h laden, {a(p.discharge_ma)} entladen bis "
                f"{v(p.discharge_cut_mv)}, ohne Zeitlimit, dauert {hours} h und mehr")
    return f"{a(p.charge_ma)} bis {v(p.charge_cut_mv)}"


# ------------------------------------------------------------------ cells


def parse_code(code: str) -> tuple[str, int]:
    """'enEAA07' -> ('EneAA', 7). Case does not matter, longest prefix wins.

    Keys that end in a digit are written with a hyphen: 'LaddaAA2450-07'.
    """
    raw = code.strip().replace(" ", "")
    low = raw.lower()
    for key in sorted(MODELS, key=len, reverse=True):
        if not MODELS[key].numbered or not low.startswith(key.lower()):
            continue
        rest = raw[len(key):].lstrip("-")
        if rest.isdigit() and 1 <= len(rest) <= 2 and int(rest) > 0:
            return key, int(rest)
    raise ValueError(f"Unbekannte Akkunummer: {code}")


def make_code(model_key: str, number: int) -> str:
    sep = "-" if model_key[-1].isdigit() else ""
    return f"{model_key}{sep}{number:02d}"


def canonical(code: str) -> str:
    """Normalized code as stored; unknown codes come back trimmed."""
    try:
        return make_code(*parse_code(code))
    except ValueError:
        return code.strip()


def cell_health(cell: dict[str, Any]) -> dict[str, Any]:
    """Health info from a stored cell dict (see storage layout in manager)."""
    model = MODELS[cell["model"]]
    nominal = int(cell.get("nominal_mah") or model.default_mah)
    tests = cell.get("tests", [])
    irs = [x for x in cell.get("ir", []) if x]
    last = tests[-1] if tests else None
    pct = round(100 * last["mah"] / nominal) if last else None
    ir_now = statistics.median(irs[-3:]) if irs else None
    ir_base = statistics.median(irs[:3]) if len(irs) >= 3 else None
    return {
        "health_pct": pct,
        "last_test": last,
        "ir_mohm": round(ir_now) if ir_now else None,
        "ir_base_mohm": round(ir_base) if ir_base else None,
        "cycles": int(cell.get("cycles", 0)),
    }


def type_ir_median(peers: list[dict[str, Any]]) -> float | None:
    """Median IR of other cells of the same type (each cell's current value).

    Needs at least three cells with readings, otherwise there is nothing
    sensible to compare against.
    """
    vals = []
    for c in peers:
        irs = [x for x in c.get("ir", []) if x]
        if irs:
            vals.append(statistics.median(irs[-3:]))
    return statistics.median(vals) if len(vals) >= 3 else None


def weak_reasons(
    cell: dict[str, Any],
    rules: dict[str, Any] | None = None,
    peers: list[dict[str, Any]] | None = None,
) -> list[str]:
    """Why a cell counts as weak; empty list if it does not."""
    return assess_health(cell, rules, type_ir_median(peers or []))[1]


def group_medians(cells: dict[str, dict[str, Any]]) -> dict[str, float | None]:
    """Sort once. Skip one occurrence of the cell's value, even with ties."""
    values = {}
    for code, cell in cells.items():
        readings = [x for x in cell.get("ir", []) if x]
        if readings:
            values[code] = statistics.median(readings[-3:])
    ordered = sorted(values.values())
    result = {}
    for code in cells:
        skip = bisect_left(ordered, values[code]) if code in values else len(ordered)
        n = len(ordered) - int(code in values)
        if n < 3:
            result[code] = None
            continue
        left, right = (n - 1) // 2, n // 2
        low = ordered[left + int(left >= skip)]
        high = ordered[right + int(right >= skip)]
        result[code] = (low + high) / 2
    return result


def assess_health(cell: dict[str, Any], rules: dict[str, Any] | None,
                  med: float | None) -> tuple[dict[str, Any], list[str]]:
    """Use the unrounded peer median for the strict threshold comparison."""
    r = {**DEFAULT_RULES, **(rules or {})}
    h = cell_health(cell)
    out = []
    limit = r[f"weak_{MODELS[cell['model']].chemistry}_pct"]
    if h["health_pct"] is not None and h["health_pct"] < limit:
        out.append("capacity")
    irs = [x for x in cell.get("ir", []) if x]
    if h["ir_mohm"] and h["ir_base_mohm"] and len(irs) >= 6:
        if h["ir_mohm"] > h["ir_base_mohm"] * (1 + r["weak_ir_rise_pct"] / 100):
            out.append("ir_rise")
    if med and irs:
        cap = med * (1 + r["weak_ir_type_pct"] / 100)
        hits = sum(1 for x in irs[-3:] if x > cap)
        if hits >= min(3, max(1, int(r["weak_ir_type_hits"]))):
            out.append("ir_type")
    return h, out


def is_weak(
    cell: dict[str, Any],
    rules: dict[str, Any] | None = None,
    peers: list[dict[str, Any]] | None = None,
) -> bool:
    return bool(weak_reasons(cell, rules, peers))


# ---------------------------------------------------------------- planner


@dataclass(slots=True)
class SlotRequest:
    slot: int
    cell: str | None = None  # code like "AA07"
    model: str | None = None  # for "ohne Nr."


@dataclass(slots=True)
class SlotPlan:
    slot: int
    ok: bool
    cell: str | None
    model: str
    action: str
    params: ProfileParams | None = None
    summary: str = ""
    reason: str = ""
    warnings: list[str] = field(default_factory=list)
    last_info: str = ""
    label: str = ""  # program name shown (own programs carry their own)

    def to_dict(self) -> dict[str, Any]:
        return {
            "slot": self.slot,
            "ok": self.ok,
            "cell": self.cell,
            "model": self.model,
            "model_label": MODELS[self.model].label if self.model in MODELS else self.model,
            "action": self.action,
            "action_label": self.label or ACTION_LABEL.get(self.action, self.action),
            "params": self.params.to_dict() if self.params else None,
            "summary": self.summary,
            "reason": self.reason,
            "warnings": self.warnings,
            "last_info": self.last_info,
        }


def _v(mv: int) -> str:
    return f"{mv / 1000:.2f}".replace(".", ",") + " V"


def plan_start(
    requests: list[SlotRequest],
    action: str,
    statuses: dict[int, SlotStatus],
    cells: dict[str, dict[str, Any]],
    active_cells: dict[str, int],
    rules: dict[str, Any] | None = None,
) -> list[SlotPlan]:
    """Check every requested slot and compute its profile. Never raises."""
    plans: list[SlotPlan] = []
    seen: set[str] = set()
    slots: set[int] = set()
    for req in requests:
        model_key = req.model or ""
        cell = None
        if req.cell:
            req.cell = canonical(req.cell)
            code = req.cell
            cell = cells.get(code)
            model_key = cell["model"] if cell else model_key
        plan = SlotPlan(slot=req.slot, ok=False, cell=req.cell, model=model_key, action=action)
        plans.append(plan)
        st = statuses.get(req.slot)
        if req.slot in slots:
            plan.reason = f"Schacht {req.slot + 1} wurde doppelt angegeben"
            continue
        slots.add(req.slot)
        if req.cell and cell is None:
            plan.reason = f"Akku {req.cell} ist nicht angelegt"
            continue
        if req.cell:
            code = req.cell
            if code in seen:
                plan.reason = f"{code} wurde doppelt eingegeben"
                continue
            other = active_cells.get(code)
            if other is not None and other != req.slot:
                plan.reason = f"{code} läuft bereits in Schacht {other + 1}"
                continue
        if model_key not in MODELS:
            plan.reason = "Akkutyp fehlt"
            continue
        model = MODELS[model_key]
        own = cell is not None  # without a number: standard programs only (F13)
        if action not in programs_for(model, own):
            plan.reason = (
                f"{ACTION_LABEL.get(action, action)} gibt es für {model.label} nicht"
                if action not in actions_for(model)
                else f"{ACTION_LABEL.get(action, action)} ist für {model.label} nicht vorgesehen"
            )
            continue
        if st is None:
            plan.reason = "Kein Status vom Lader"
            continue
        if st.is_working:
            plan.reason = "Schacht läuft bereits"
            continue
        if not st.occupied:
            plan.reason = "Schacht ist leer"
            continue
        lo, hi = start_window(model, rules)
        if not st.stale and not lo <= st.voltage_mv <= hi:
            plan.reason = voltage_reason(st.voltage_mv, model)
            if chemistry_of(model).start_mv and st.voltage_mv < lo:
                plan.reason = (f"{st.voltage_mv} mV liegt unter der Startspannung von {lo} mV für {model.label}, "
                               "einstellbar unter „Programme & Regeln“")
            continue
        cap = int(cell["capacity_mah"]) if cell else model.default_mah
        if action == ACTION_BREAKIN:
            why = breakin_possible(model, (cell or {}).get("nominal_mah") or cap)
            if why:
                plan.reason = why
                continue
        try:
            plan.params = program_params(
                model, cap, action, rules, own=own, nominal_mah=(cell or {}).get("nominal_mah"))
        except ValueError as err:
            plan.reason = str(err)
            continue
        plan.summary = params_summary(plan.params, action)
        plan.label = program_label(model, action, own)
        if cell:
            h = cell_health(cell)
            if h["last_test"]:
                plan.last_info = f"zuletzt {h['last_test']['mah']} mAh ({h['health_pct']} %)"
            else:
                plan.last_info = "noch kein Kapazitätstest"
        plan.ok = True
        if req.cell:
            seen.add(req.cell)
    return plans


def common_actions(model_keys: list[str]) -> list[str]:
    """Actions every given model supports, in display order."""
    if not model_keys:
        return []
    sets = [actions_for(MODELS[m]) for m in model_keys if m in MODELS]
    if not sets:
        return []
    return [a for a in sets[0] if all(a in s for s in sets[1:])]


# ---------------------------------------------------------------- forecast

# Rough open-circuit voltage of Li-Ion (NMC/NCA) vs. state of charge (%).
LI_OCV = ((3000, 0), (3300, 3), (3500, 8), (3600, 15), (3700, 35), (3800, 55),
          (3900, 70), (4000, 82), (4100, 92), (4200, 100))
LI_SOC_AT_CV = 0.85  # share of the capacity charged when 4.2 V is reached
DEFAULT_CV_TAIL_MIN = 25.0
NI_FULL_FACTOR = 1.2  # NiMH takes up to 120 % (also the capacity cut)


def li_soc(voltage_mv: int, current_ma: int = 0, ir_mohm: int | None = None) -> float:
    """State of charge 0..1 from voltage, corrected by I x R while charging."""
    v = voltage_mv - current_ma * (ir_mohm or 0) / 1000
    if v <= LI_OCV[0][0]:
        return 0.0
    for (v0, s0), (v1, s1) in zip(LI_OCV, LI_OCV[1:]):
        if v <= v1:
            return (s0 + (s1 - s0) * (v - v0) / (v1 - v0)) / 100
    return 1.0


def cv_tail_min(cell: dict[str, Any] | None) -> float:
    tails = (cell or {}).get("cv_tail_min") or []
    return statistics.median(tails) if tails else DEFAULT_CV_TAIL_MIN


def forecast_minutes(
    family: str,
    action: str,
    params: dict[str, Any],
    capacity_mah: int,
    status: int,
    voltage_mv: int,
    current_ma: int,
    charged_mah: int,
    ir_mohm: int | None,
    sess: dict[str, Any],
    cell: dict[str, Any] | None,
    now: float,
) -> tuple[float, str] | None:
    """Minutes until the run ends and how sure that is ("ca." or "spätestens").

    NiMH: the charge level at the start is unknown, so the time is counted
    from empty up to the capacity cut, an upper bound. Li-Ion: charge level
    from the voltage, constant current up to ~85 %, then the constant
    voltage phase as learned for this cell.
    """
    from .protocol import STATUS_CHARGE, STATUS_DISCHARGE, STATUS_PAUSE

    if action in (ACTION_DISCHARGE, ACTION_CYCLE, ACTION_BREAKIN):
        return None  # no forecast for these programs yet

    cap = max(1, int(capacity_mah))
    chg = max(1, int(params.get("charge_ma") or 1))
    dis = max(1, int(params.get("discharge_ma") or 1))
    rest = float(params.get("charge_rest_min") or 0)
    tail = cv_tail_min(cell)
    phase_min = (now - sess.get("phase_since", now)) / 60
    kind = "spätestens" if family == FAMILY_NI else "ca."

    # NiMH stops at the latest at the capacity cut of the profile
    ni_full = int(params.get("capacity_mah") or cap * NI_FULL_FACTOR)

    def full_charge_from_empty() -> float:
        if family == FAMILY_NI:
            return ni_full / chg * 60
        return cap * LI_SOC_AT_CV / chg * 60 + tail

    def charge_left() -> float:
        if family == FAMILY_NI:
            return max(1.0, (ni_full - charged_mah) / chg * 60)
        cut = int(params.get("charge_cut_mv") or 4200)
        in_cv = sess.get("cv_since") or (voltage_mv >= cut - 20 and current_ma < chg * 0.9)
        if in_cv:
            since = sess.get("cv_since", now)
            return max(2.0, tail - (now - since) / 60)
        soc = li_soc(voltage_mv, current_ma, ir_mohm)
        return max(0.0, (LI_SOC_AT_CV - soc) * cap / chg * 60) + tail

    if action == ACTION_STORAGE:
        if family != FAMILY_LI:
            return None
        target = li_soc(int(params.get("keep_mv") or 3800))
        soc = li_soc(voltage_mv, current_ma if status == STATUS_CHARGE else -current_ma, ir_mohm)
        rate = chg if soc < target else dis
        return max(2.0, abs(target - soc) * cap / rate * 60 + 10), "ca."

    if action != ACTION_TEST:
        if status != STATUS_CHARGE:
            return None
        return charge_left(), kind

    # capacity test: charge, rest, discharge, rest, charge
    seen_dis = bool(sess.get("max_dis")) or status == STATUS_DISCHARGE
    discharge_full = cap / dis * 60
    if status == STATUS_CHARGE and not seen_dis:
        return charge_left() + rest + discharge_full + rest + full_charge_from_empty(), kind
    if status == STATUS_PAUSE and not seen_dis:
        return max(0.0, rest - phase_min) + discharge_full + rest + full_charge_from_empty(), kind
    if status == STATUS_DISCHARGE:
        left = max(1.0, (cap - charged_mah) / dis * 60)
        return left + rest + full_charge_from_empty(), kind
    if status == STATUS_PAUSE:
        return max(0.0, rest - phase_min) + full_charge_from_empty(), kind
    if status == STATUS_CHARGE:
        return charge_left(), kind
    return None
