"""End-of-run forecast."""

from custom_components.skyrc_mc3000 import protocol as p
from custom_components.skyrc_mc3000 import rules as r

from .fake_charger import FakeClient
from .test_integration import _custom, _poll, setup  # noqa: F401


def _f(family, action, status, mv, ma, mah, sess=None, cell=None, cap=2000, now=10_000.0, **params):
    pr = {"charge_ma": 1000, "discharge_ma": 400, "charge_rest_min": 60, "charge_cut_mv": 4200, "keep_mv": 3800}
    pr.update(params)
    return r.forecast_minutes(family, action, pr, cap, status, mv, ma, mah, None, sess or {}, cell, now)


def test_nimh_is_upper_bound():
    m, kind = _f("ni", "charge", p.STATUS_CHARGE, 1400, 1000, 400)
    assert kind == "spätestens"
    assert m == (2000 * 1.2 - 400) / 1000 * 60  # 120 min


def test_li_from_voltage_and_cv_tail():
    empty, kind = _f("li", "charge", p.STATUS_CHARGE, 3500, 1000, 0, cap=3000)
    half, _ = _f("li", "charge", p.STATUS_CHARGE, 3800, 1000, 0, cap=3000)
    assert kind == "ca." and empty > half > 25
    # constant voltage phase: learned tail minus time already spent there
    cv, _ = _f("li", "charge", p.STATUS_CHARGE, 4200, 400, 2500, sess={"cv_since": 10_000 - 600},
               cell={"cv_tail_min": [30, 40, 50]}, cap=3000)
    assert cv == 30  # median 40 - 10 min


def test_test_counts_all_phases():
    first, _ = _f("li", "test", p.STATUS_CHARGE, 3700, 1000, 0, cap=3000)
    dis, _ = _f("li", "test", p.STATUS_DISCHARGE, 3700, 600, 1000, sess={"max_dis": 1000}, cap=3000, discharge_ma=600)
    last, _ = _f("li", "test", p.STATUS_CHARGE, 3700, 1000, 100, sess={"max_dis": 2900}, cap=3000)
    assert first > dis > last
    # discharge: 2000 mAh left at 600 mA = 200 min, rest 60, charge from empty 153 + 25
    assert round(dis) == round(200 + 60 + 3000 * 0.85 / 1000 * 60 + 25)


def test_no_forecast_when_not_charging():
    assert _f("ni", "charge", p.STATUS_PAUSE, 1400, 0, 0) is None


async def test_forecast_in_state_and_sensor(hass, setup):
    mgr = setup.runtime_data
    fake = FakeClient.instances[-1]
    mgr.save_cell("AAP01", {"nominal_mah": 2500})
    await _poll(hass, setup)
    res = await mgr.start([{"slot": 0, "cell": "AAP01"}], "charge")
    assert res[0]["ok"], res
    fake.slots[0].current_ma = 1250
    await _poll(hass, setup)
    fin = mgr.state()["slots"][0]["session"]["finish"]
    assert fin["kind"] == "spätestens" and fin["ts"] % 300 == 0
    state = hass.states.get("sensor.mc3000_slot_1_finish_time")
    assert state is not None and state.state not in ("unknown", "unavailable")
    assert state.attributes["estimate"] == "latest"


async def test_cv_tail_is_learned(hass, setup):
    from unittest.mock import patch

    mgr = setup.runtime_data
    fake = FakeClient.instances[-1]
    mgr.save_cell("18-01", {})
    fake.live_voltage[1] = 3700
    await _poll(hass, setup)
    res = await mgr.start([{"slot": 1, "cell": "18-01"}], "charge")
    assert res[0]["ok"], res
    st = fake.slots[1]
    import time

    base = time.time()
    st.voltage_mv, st.current_ma = 4195, 600
    for minute in range(31):  # one poll a minute, so no gap is counted
        if minute == 30:
            st.status = p.STATUS_DONE
        with patch("custom_components.skyrc_mc3000.manager._now", return_value=base + minute * 60):
            await _poll(hass, setup)
    c = mgr.data["cells"]["18-01"]
    assert c.get("cv_tail_min") == [30.0], (c.get("history"), mgr.data["sessions"])


async def test_curves_are_kept_small_and_exported(hass, setup, hass_ws_client):
    from custom_components.skyrc_mc3000.const import DOMAIN

    mgr = setup.runtime_data
    mgr.save_cell("AA01", {})
    cell = mgr.data["cells"]["AA01"]
    sess = {"action": "test", "params": {"charge_ma": 950, "discharge_ma": 400},
            "log": [[i * 30, 1300, 950, i, 1] for i in range(1000)]}
    for i in range(12):
        for kind in ("tests", "charges"):
            mgr._keep_curve("AA01", kind, sess, cell, i)
    runs = (await mgr.export_curves())["AA01"]["tests"]
    assert len(runs) == 5 and len(runs[0]["log"]) <= 150 and runs[0]["log"][-1][0] == 999 * 30
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/curves_export"})
    res = await ws.receive_json()
    assert res["success"] and res["result"]["curves"]["AA01"]["tests"]
    assert [row["ts"] for row in res["result"]["curves"]["AA01"]["charges"]] == list(range(2, 12))
    assert "_id" not in runs[0]
    from .test_integration import _restart
    await _restart(hass, setup)
    mgr = setup.runtime_data
    assert mgr._legacy_curves is None and not mgr._archive.state["pending"]
    assert (await mgr.export_curves()) == res["result"]["curves"]
    mgr._keep_curve("AA01", "tests", sess, mgr.data["cells"]["AA01"], 12)
    assert [t["ts"] for t in (await mgr.export_curves())["AA01"]["tests"]] == list(range(8, 13))
    mgr.delete_cells(["AA01"])
    assert "AA01" not in await mgr.export_curves()
