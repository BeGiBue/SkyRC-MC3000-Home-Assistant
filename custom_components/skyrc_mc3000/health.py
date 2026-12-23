"""On-demand advice for the cell editor. Never changes the planner's weak flag."""
from __future__ import annotations

from typing import Any

from . import rules as r

# Store the programmed settings, not measured currents. No reconstruction
# from today's rules for older runs.
SETTINGS = ("chem", "mode", "cycle_mode", "charge_cut_mv", "discharge_cut_mv",
            "charge_rest_min", "discharge_rest_min", "delta_v_mv", "temp_cut_c", "cycle_count")
CURRENTS = ("charge_ma", "discharge_ma", "charge_term_ma")
CURRENT_TOLERANCE = 10


def conditions(session):
    params = session.get("params") or {}
    result = {k: params[k] for k in SETTINGS + CURRENTS + ("time_limit_min",) if k in params}
    result.update(session.get("test_factors", {}))
    if "discharge_temp_c" in session:
        result["temp_c"] = session["discharge_temp_c"]
    return result


def compare(pair):
    if len(pair) < 2:
        return "single"
    if pair[0].get("source") != pair[1].get("source"):
        return "settings"  # test, cycle and break-in never confirm each other
    a, b = [t.get("conditions") or {} for t in pair]
    if any(a[k] != b[k] for k in SETTINGS if k in a and k in b):
        return "settings"
    # Limits scale with the calculation capacity. Compare their rules,
    # not rounding changes in minutes when the owner updates capacity.
    for k in ("time_limit_factor", "capacity_cut_factor"):
        if k in a and k in b and a[k] != b[k]:
            return "settings"
    if "time_limit_min" in a and "time_limit_min" in b:
        if bool(a["time_limit_min"]) != bool(b["time_limit_min"]):
            return "settings"
        if "time_limit_factor" not in a or "time_limit_factor" not in b:
            if a["time_limit_min"] != b["time_limit_min"]:
                return "settings"
    for k in CURRENTS:
        if k in a and k in b and abs(a[k] - b[k]) * 100 > CURRENT_TOLERANCE * max(a[k], b[k]):
            return "current"
    if any(k not in a or k not in b for k in SETTINGS + CURRENTS):
        return "legacy"
    return "matched"


def advice(cell: dict[str, Any], peers, rules):
    config = r.DEFAULT_RULES | rules
    model = r.MODELS[cell["model"]]
    chem = model.chemistry
    nominal = int(cell.get("nominal_mah") or model.default_mah)
    limit = config[f"weak_{chem}_pct"]
    med = r.type_ir_median(peers)
    h, reasons = r.assess_health(cell, config, med)
    ir = [v for v in cell.get("ir", []) if v]
    own_limit, peer_limit, hits, own_hits, comparable_ir = comparisons(ir, h["ir_base_mohm"], med, config)
    warning = "ir_rise" in reasons or "ir_type" in reasons
    level, comparison = classify(cell, config, reasons, comparable_ir, hits, own_hits)
    tests = cell.get("tests", []) if chem != "ram" else []
    low = bool(tests and "capacity" in reasons)
    return dict(level=level, chemistry=chem, nominal=nominal, limit=limit,
                percent=round(100 * tests[-1]["mah"] / nominal, 1) if tests else None,
                change=tests[-1]["mah"] - tests[0]["mah"] if len(tests) >= 2 else None,
                comparison=comparison, low=low, warning=warning, comparable_ir=comparable_ir,
                ir_count=len(ir), own_limit=own_limit, own_hits=own_hits, peer_limit=peer_limit,
                peer_median=med, hits=hits, required=config["weak_ir_type_hits"],
                rise_pct=config["weak_ir_rise_pct"], type_pct=config["weak_ir_type_pct"])


def classify(cell, config, reasons, comparable_ir, hits, own_hits):
    """Use the same decision order in the compact list and full advice."""
    model = r.MODELS[cell["model"]]
    chem = model.chemistry
    nominal = int(cell.get("nominal_mah") or model.default_mah)
    limit = config[f"weak_{chem}_pct"]
    warning = "ir_rise" in reasons or "ir_type" in reasons
    repeated = ("ir_rise" in reasons and own_hits >= 2) or ("ir_type" in reasons and hits >= 2)
    tests = cell.get("tests", []) if chem != "ram" else []
    pair = tests[-2:]
    comparison = compare(pair)
    low = bool(tests and "capacity" in reasons)
    confirmed = (low and comparison in ("legacy", "matched")
                 and all(not t.get("estimated") and round(100 * t["mah"] / nominal) < limit for t in pair))
    if confirmed and repeated:
        level = "retire"
    elif warning or (low and not confirmed):
        level = "check"
    elif confirmed:
        level = "limited"
    elif not tests or tests[-1].get("estimated") or not comparable_ir:
        level = "unknown"
    else:
        level = "normal"
    return level, comparison


def comparisons(ir, base, med, config):
    """IR thresholds only need the latest six valid values and K2's reference."""
    own_limit = base * (1 + config["weak_ir_rise_pct"] / 100) if base and len(ir) >= 6 else None
    peer_limit = med * (1 + config["weak_ir_type_pct"] / 100) if med else None
    hits = sum(v > peer_limit for v in ir[-3:]) if peer_limit else None
    own_hits = sum(v > own_limit for v in ir[-3:]) if own_limit else None
    comparable_ir = bool(ir and (own_limit or peer_limit))
    return own_limit, peer_limit, hits, own_hits, comparable_ir
