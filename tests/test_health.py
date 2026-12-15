"""Weak-cell rules: capacity, own IR rise, IR compared with the same type."""

from custom_components.skyrc_mc3000 import rules as r


def cell(ir=(), tests=(), model="AA", nominal=2000):
    return {"model": model, "nominal_mah": nominal, "capacity_mah": nominal,
            "ir": list(ir), "tests": [{"mah": m, "ts": 0} for m in tests]}


PEERS = [cell(ir=[40, 41, 39]), cell(ir=[42]), cell(ir=[38, 40])]


def test_bad_on_arrival_by_capacity():
    assert r.weak_reasons(cell(tests=[1400])) == ["capacity"]
    assert not r.is_weak(cell(tests=[1900]))


def test_ir_against_type_needs_two_of_last_three():
    # one outlier is treated as a measurement error
    assert not r.is_weak(cell(ir=[40, 95, 41]), peers=PEERS)
    assert r.weak_reasons(cell(ir=[95, 41, 97]), peers=PEERS) == ["ir_type"]
    # older high readings no longer count
    assert not r.is_weak(cell(ir=[95, 97, 40, 41, 42]), peers=PEERS)


def test_ir_type_needs_three_peers_with_readings():
    few = PEERS[:2] + [cell()]
    assert r.type_ir_median(few) is None
    assert not r.is_weak(cell(ir=[95, 97, 99]), peers=few)


def test_ir_type_hits_setting():
    rules = {"weak_ir_type_hits": 3}
    assert not r.is_weak(cell(ir=[95, 41, 97]), rules, PEERS)
    assert r.is_weak(cell(ir=[95, 96, 97]), rules, PEERS)


def test_own_rise_still_works():
    assert r.weak_reasons(cell(ir=[40, 40, 40, 70, 70, 70])) == ["ir_rise"]


def test_rules_per_chemistry():
    from custom_components.skyrc_mc3000 import rules as r

    r.set_models([dict(t) for t in r.DEFAULT_TYPES])
    view = {c["key"]: c for c in r.chemistries_view()}
    assert {"ni", "li", "nicd", "nizn", "ram", "lihv", "life", "lto", "naion"} == set(view)
    assert {f["key"] for f in view["li"]["fields"]} >= {"li_charge_c", "li_storage_mv", "li_term_ma"}
    assert "ni_delta_v_mv" in {f["key"] for f in view["ni"]["fields"]}
    # old flat rule names keep working, so stored settings need no migration
    assert r.DEFAULT_RULES["li_charge_c"] == 0.3 and r.DEFAULT_RULES["weak_ni_pct"] == 75
    assert r.MODELS["AA"].chemistry == "ni" and r.MODELS["18"].chemistry == "li"


def test_group_medians_match_individual_comparison():
    from random import Random

    rng = Random(31)
    for count in range(1, 25):
        cells = {str(i): cell([rng.choice([None, 0, 39, 40, 40, 41, 60, 61, 99])
                               for _ in range(rng.randrange(10))]) for i in range(count)}
        medians = r.group_medians(cells)
        for key, current in cells.items():
            peers = [c for k, c in cells.items() if k != key]
            assert medians[key] == r.type_ir_median(peers)
            for hits in (1, 2, 3):
                rules = {"weak_ir_type_hits": hits}
                health, reasons = r.assess_health(current, rules, medians[key])
                assert health == r.cell_health(current)
                assert reasons == r.weak_reasons(current, rules, peers)


def test_strict_thresholds_and_valid_count():
    assert not r.weak_reasons(cell([40, 0, 40, 40, 99, 99]))
    assert not r.weak_reasons(cell([40] * 3 + [60] * 3), peers=PEERS)
    assert r.weak_reasons(cell([40] * 3 + [61] * 3), peers=PEERS) == ["ir_rise", "ir_type"]
