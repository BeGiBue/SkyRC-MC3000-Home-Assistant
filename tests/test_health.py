"""Weak-cell rules: capacity, own IR rise, IR compared with the same type."""

from custom_components.skyrc_mc3000 import rules as r


def cell(ir=(), tests=(), model="AA", nominal=2000, retired=False):
    return {"model": model, "nominal_mah": nominal, "capacity_mah": nominal,
            "ir": list(ir), "tests": [{"mah": m, "ts": 0} for m in tests],
            "retired": retired}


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
    few = PEERS[:2] + [cell(), cell(ir=[100], retired=True)]
    assert r.type_ir_median(few) is None
    assert not r.is_weak(cell(ir=[95, 97, 99]), peers=few)


def test_ir_type_hits_setting():
    rules = {"weak_ir_type_hits": 3}
    assert not r.is_weak(cell(ir=[95, 41, 97]), rules, PEERS)
    assert r.is_weak(cell(ir=[95, 96, 97]), rules, PEERS)


def test_own_rise_still_works():
    assert r.weak_reasons(cell(ir=[40, 40, 40, 70, 70, 70])) == ["ir_rise"]
