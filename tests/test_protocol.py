from custom_components.skyrc_mc3000 import protocol as p
from custom_components.skyrc_mc3000 import rules as r


def test_frame_checksum():
    f = p.cmd_status(2)
    assert len(f) == 20 and f[0] == 0x0F and f[1] == 0x55 and f[2] == 2
    assert f[19] == (0x0F + 0x55 + 2) & 0xFF


def test_profile_layout_matches_reference():
    # Reference frame from mc3000-mcp build_profile(slot_mask=1, NiMH, charge,
    # capacity 2000, defaults) to make sure the byte layout is identical.
    params = p.ProfileParams(
        chem=3, mode=0, capacity_mah=2000, charge_ma=1000, discharge_ma=500,
        charge_cut_mv=1650, discharge_cut_mv=1000, charge_term_ma=50,
        discharge_term_ma=500, delta_v_mv=3, trickle_ma=10, keep_mv=1000, temp_cut_c=45,
        cycle_mode=0,
    )
    data = p.build_profile(1, params)
    assert len(data) == 40
    assert data[:5] == bytes([0x0F, 0x11, 1, 3, 0])
    assert data[5:7] == (2000).to_bytes(2, "big")
    assert data[7:9] == (1000).to_bytes(2, "big")
    assert data[11:13] == (1650).to_bytes(2, "big")
    assert data[22] == 3 and data[23] == 1
    assert data[24:26] == (1000).to_bytes(2, "big") and data[26] == 45
    tmp = bytearray(data); tmp[39] = 0
    assert data[39] == sum(tmp) & 0xFF


def test_parse_status():
    raw = bytearray(20)
    raw[0:7] = bytes([0x0F, 0x55, 1, 6, 0, 0, 1])
    raw[9:11] = (1420).to_bytes(2, "big")
    raw[11:13] = (950).to_bytes(2, "big")
    raw[13:15] = (812).to_bytes(2, "big")
    raw[15] = 29
    raw[16:18] = (38).to_bytes(2, "big")
    st = p.parse_status(bytes(raw))
    assert st.slot == 1 and st.chem == 6 and st.status_text == "charging"
    assert st.voltage_mv == 1420 and st.capacity_mah == 812 and st.ir_mohm == 38
    assert st.is_working and st.occupied


def test_rules_li():
    m = r.MODELS["18"]
    c = r.compute_params(m, 3000, "charge")
    assert (c.charge_ma, c.charge_cut_mv) == (900, 4200)
    assert c.charge_term_ma == 100  # 10 % of 900 is below the 100 mA floor
    assert r.compute_params(m, 3000, "fast").charge_term_ma == 150
    f = r.compute_params(m, 3000, "fast")
    assert f.charge_ma == 1500
    t3 = r.compute_params(m, 3000, "turbo")
    assert t3.charge_ma == 1500  # generic 18650: capped at 1.5 A
    t = r.compute_params(m, 3000, "test")
    assert t.charge_term_ma == 100  # charged full, not stopped at CV start
    assert r.compute_params(r.MODELS["AA"], 1900, "test").charge_term_ma == 950
    assert t.mode == p.Mode.CYCLE and t.discharge_ma == 600 and t.discharge_cut_mv == 3000
    assert (t.charge_rest_min, t.discharge_rest_min) == (60, 60)
    assert r.compute_params(r.MODELS["AA"], 1900, "test").mode == p.Mode.REFRESH
    s = r.compute_params(m, 3000, "storage")
    assert s.mode == p.Mode.STORAGE and s.keep_mv == 3800
    assert r.compute_params(r.MODELS["21"], 5000, "fast").charge_ma == 2500
    assert r.compute_params(r.MODELS["21"], 5000, "turbo").charge_ma == 3000


def test_rules_eneloop_and_override():
    m = r.MODELS["AAP"]
    c = r.compute_params(m, 2500, "charge")
    assert c.chem == p.Chem.ENELOOP and c.charge_ma == 1250 and c.capacity_mah == 3000
    o = r.compute_params(m, 2500, "charge", overrides={"charge_ma": 800})
    assert o.charge_ma == 800
    import pytest
    with pytest.raises(ValueError):
        r.compute_params(m, 2500, "charge", overrides={"charge_cut_mv": 4200})
    with pytest.raises(ValueError):
        r.compute_params(m, 2500, "storage")
    assert r.compute_params(m, 2500, "fast").charge_ma == 1900  # 0.75 C, rounded to 50 mA
    assert r.compute_params(m, 2500, "turbo").charge_ma == 2500


def test_parse_code():
    assert r.parse_code("aaap07") == ("AAAP", 7)
    assert r.parse_code("AAA12") == ("AAA", 12)
    assert r.parse_code("AA01") == ("AA", 1)
    assert r.parse_code("1803") == ("18", 3)


def _st(slot, mv, status=0):
    return p.SlotStatus(slot, 0, 0, 0, status, 0, mv, 0, 0, 25, None, 0)


def test_planner_blocks_wrong_chemistry_and_running():
    cells = {
        "AA07": {"model": "AA", "capacity_mah": 1900, "nominal_mah": 1900},
        "18-03": {"model": "18", "capacity_mah": 3000, "nominal_mah": 3000},
    }
    statuses = {0: _st(0, 1400, 1), 2: _st(2, 3710), 3: _st(3, 1280)}
    plans = r.plan_start(
        [r.SlotRequest(2, "AA07"), r.SlotRequest(3, "AA07"), r.SlotRequest(0, "1803")],
        "charge", statuses, cells, {}, None,
    )
    assert not plans[0].ok and "passt nicht" in plans[0].reason
    assert plans[1].ok and plans[1].params.charge_ma == 950
    assert not plans[2].ok and "läuft" in plans[2].reason


def test_weak_and_health():
    cell = {"model": "AAP", "capacity_mah": 2500, "nominal_mah": 2500,
            "tests": [{"ts": 1, "mah": 1800}]}
    assert r.cell_health(cell)["health_pct"] == 72
    assert r.is_weak(cell)
    cell["tests"].append({"ts": 2, "mah": 2300})
    assert not r.is_weak(cell)


def test_stale_standby():
    st = p.SlotStatus(0, 6, 0, 0, 0, 0, 1270, 0, 10, 25, None, 0)
    assert st.stale and st.occupied
    fresh = p.SlotStatus(0, 6, 0, 0, 0, 0, 0, 0, 0, 25, None, 0)
    assert not fresh.stale and not fresh.occupied


def test_custom_types():
    try:
        r.set_models([
            {"key": "EneAA", "label": "Eneloop AA", "chem": "eneloop", "mah": 1900},
            {"key": "EneAAP", "label": "Eneloop Pro AA", "chem": "eneloop", "mah": 2500},
            {"key": "LaddaAA2450", "label": "LADDA AA 2450", "chem": "eneloop", "mah": 2450},
            {"key": "LaddaAA1900", "label": "LADDA AA 1900", "chem": "eneloop", "mah": 1900},
        ])
        assert r.parse_code("eneaap7") == ("EneAAP", 7)
        assert r.parse_code("EneAA07") == ("EneAA", 7)
        assert r.canonical("laddaaa245007") == "LaddaAA2450-07"
        assert r.canonical("LaddaAA2450-07") == "LaddaAA2450-07"
        assert r.MODELS["LaddaAA2450"].chem == p.Chem.ENELOOP
        import pytest
        with pytest.raises(ValueError):
            r.validate_types([
                {"key": "AB", "label": "x", "chem": "nimh", "mah": 1000},
                {"key": "AB1", "label": "y", "chem": "nimh", "mah": 1000},
            ])
        with pytest.raises(ValueError):
            r.validate_types([{"key": "A-B", "label": "x", "chem": "nimh", "mah": 1000}])
    finally:
        r.set_models(r.DEFAULT_TYPES)


def test_type_limits_30q():
    try:
        r.set_models([
            {"key": "Sam30Q", "label": "Samsung 30Q", "chem": "liion", "mah": 3000, "max_ma": 4000, "test_cut_mv": 2500},
            {"key": "Weak", "label": "schwache Zelle", "chem": "liion", "mah": 3000, "max_ma": 1000},
        ])
        q = r.MODELS["Sam30Q"]
        assert r.compute_params(q, 3000, "turbo").charge_ma == 3000  # MC3000 limit, below 4 A
        assert r.compute_params(q, 3000, "test").discharge_cut_mv == 2500
        w = r.MODELS["Weak"]
        assert r.compute_params(w, 3000, "fast").charge_ma == 1000
        assert r.compute_params(w, 3000, "test").discharge_cut_mv == 3000
        import pytest
        with pytest.raises(ValueError):
            r.validate_types([{"key": "X", "label": "x", "chem": "liion", "mah": 3000, "test_cut_mv": 2000}])
    finally:
        r.set_models(r.DEFAULT_TYPES)


def test_cutoffs_and_no_trickle():
    aa = r.MODELS["AAP"]
    c = r.compute_params(aa, 2500, "charge")
    assert c.trickle_ma == 0
    assert c.capacity_mah == 3000  # 120 %
    # 2500 mAh / 1250 mA = 2 h; x1.5 + 30 min = 210 min
    assert c.time_limit_min == 210
    li = r.MODELS["18"]
    t = r.compute_params(li, 3000, "test")
    # 2 x 200 min charge + 300 min discharge + 120 min rest = 820; x1.5 + 30
    assert t.time_limit_min == 1260
    big = r.compute_params(r.MODELS["21"], 5000, "test", overrides={"discharge_ma": 300})
    assert big.time_limit_min == 0  # would exceed one day: timer off
    q = r.compute_params(li, 3000, "turbo")
    assert q.time_limit_min == 210  # 120 min at 1.5 A x 1.5 + 30
    assert r.compute_params(r.MODELS["AA"], 1900, "test").trickle_ma == 0


def test_nimh_zero_dv_default():
    assert r.compute_params(r.MODELS["AA"], 1900, "charge").delta_v_mv == 0


def test_profile_ack_echoes_slot_mask():
    # real reply for slot 2 (mask 2): 0f 11 02 f0 ff ff 00 ... checksum
    frame = bytearray(20)
    frame[:6] = bytes([0x0F, 0x11, 0x02, 0xF0, 0xFF, 0xFF])
    frame[19] = sum(frame[:19]) & 0xFF
    assert p.is_ack(bytes(frame), p.Op.SET_PROFILE, 2) is True
    assert p.is_ack(bytes(frame), p.Op.SET_PROFILE, 1) is None  # for another slot
    assert p.is_ack(bytes(frame), p.Op.SET_PROFILE) is True
