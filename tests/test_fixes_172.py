"""Findings of the full review of 1.7.1, fixed in 1.7.2."""
import time
from unittest.mock import patch

import pytest

from custom_components.skyrc_mc3000 import clean, manager as manager_module
from custom_components.skyrc_mc3000 import protocol as p
from custom_components.skyrc_mc3000 import rules as r
from custom_components.skyrc_mc3000.plug import _num

from .fake_charger import FakeClient
from .test_integration import _custom, _poll, _restart, setup  # noqa: F401 (fixtures)


async def _wait_for(hass, mgr, check):
    import asyncio
    for _ in range(200):
        if check():
            return
        mgr._wake.set()
        await asyncio.sleep(0.01)
    raise AssertionError("not reached")


async def test_silent_link_is_rebuilt(hass, setup):
    """Linked but no answers: not "connected" any more, and a new connection."""
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    await _poll(hass, setup)
    links = []
    real = fake.get_status

    async def silent(slot):
        raise TimeoutError("Keine Antwort vom Lader")

    async def disconnect():
        links.append("off")
        fake.connected = False

    fake.get_status, fake.disconnect = silent, disconnect
    mgr.data["sessions"][0] = {"cell": None, "model": "AA", "action": "charge", "started": time.time(), "params": {}}
    await _wait_for(hass, mgr, lambda: links)
    assert mgr._silent >= manager_module.SILENT_LIMIT
    fake.connected = True  # linked again, still without an answer
    assert not mgr.connected and mgr.state()["connected"] is False
    await _wait_for(hass, mgr, lambda: mgr._lost_since is not None)
    fake.get_status = real
    await _wait_for(hass, mgr, lambda: mgr.connected)


@pytest.mark.parametrize("wrong", [False, True])
async def test_start_checked_after_reload(hass, setup, wrong):
    """Reload right after START: the new instance checks the program."""
    mgr = setup.runtime_data
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})

    async def no_time(*_a):  # unloaded before the check finished
        return None

    with patch.object(mgr, "_verify_started", no_time):
        await mgr.start([{"slot": 0, "cell": "AA01"}], "charge")
    assert mgr.data["sessions"][0]["unverified"]

    def meanwhile(old):
        if wrong:
            old.slots[0].mode = int(p.Mode.DISCHARGE)

    fake = await _restart(hass, setup, meanwhile)
    mgr = setup.runtime_data
    await _poll(hass, setup)
    await _poll(hass, setup)
    if wrong:
        assert not fake.slots[0].is_working and 0 not in mgr.data["sessions"]
        assert "Programm nicht übernommen. Wird gestoppt, bitte am Lader prüfen." in mgr.data["errors"][-1]["text"]
    else:
        assert fake.slots[0].is_working and "unverified" not in mgr.data["sessions"][0]
        assert not mgr.data["errors"]


async def test_normal_start_leaves_no_mark(hass, setup):
    mgr = setup.runtime_data
    await _poll(hass, setup)
    assert (await mgr.start([{"slot": 0, "model": "AA"}], "charge"))[0]["ok"]
    assert "unverified" not in mgr.data["sessions"][0]


async def test_old_instance_writes_nothing_after_unload(hass, setup):
    old = setup.runtime_data
    await _restart(hass, setup)
    with patch.object(old._store, "async_delay_save") as save:
        old._save()
    save.assert_not_called()


async def _run(hass, setup, action, mah, status=p.STATUS_CHARGE, cell="AA01", slot=0):
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    mgr.data["sessions"][slot] = {"cell": cell, "model": mgr.data["cells"][cell]["model"], "action": action,
                                  "started": time.time() - 3600, "seen_working": True, "params": {}}
    fake.slots[slot].status, fake.slots[slot].capacity_mah = status, mah
    await _poll(hass, setup)
    fake.slots[slot].status = p.STATUS_DONE
    await _poll(hass, setup)
    return mgr.data["cells"][cell]


async def test_storage_by_discharging_is_no_charge(hass, setup):
    mgr = setup.runtime_data
    mgr.save_cell("18-01", {})
    cell = await _run(hass, setup, r.ACTION_STORAGE, 1300, p.STATUS_DISCHARGE, "18-01", 1)
    entry = cell["history"][-1]
    assert (entry["charged_mah"], entry["discharged_mah"]) == (0, 1300)
    assert cell.get("cycles", 0) == 0 and cell.get("charges_since_test", 0) == 0
    cell = await _run(hass, setup, r.ACTION_STORAGE, 1300, p.STATUS_CHARGE, "18-01", 1)
    assert cell["history"][-1]["charged_mah"] == 1300 and cell["cycles"] == 1
    cell = await _run(hass, setup, r.ACTION_DISCHARGE, 900, p.STATUS_DISCHARGE, "18-01", 1)
    assert (cell["history"][-1]["charged_mah"], cell["history"][-1]["discharged_mah"]) == (0, 900)


async def test_short_top_ups_do_not_bring_the_test_closer(hass, setup):
    mgr = setup.runtime_data
    mgr.save_cell("AA01", {})
    cell = await _run(hass, setup, r.ACTION_CHARGE, 50)
    assert cell.get("charges_since_test", 0) == 0
    cell = await _run(hass, setup, r.ACTION_CHARGE, 1500)
    assert cell["charges_since_test"] == 1 and cell["cycles"] == 1


async def test_start_warning_uses_the_health_level(hass, setup):
    mgr = setup.runtime_data
    await _poll(hass, setup)
    mgr.save_cell("AA01", {"nominal_mah": 2000})
    cell = mgr.data["cells"]["AA01"]
    cell["tests"] = [{"ts": 1, "mah": 1000}]
    warnings = mgr.plan([{"slot": 0, "cell": "AA01"}], "charge")[0].warnings
    assert "AA01: Nachprüfung empfohlen (50 %)." in warnings
    cell["tests"] = [{"ts": 1, "mah": 1000}, {"ts": 2, "mah": 1000}]
    warnings = mgr.plan([{"slot": 0, "cell": "AA01"}], "charge")[0].warnings
    assert "AA01: Eingeschränkt verwendbar (50 %)." in warnings
    assert mgr.cell_view("AA01", cell, overview=True)["level"] == "limited"
    # only the resistance stands out: no share, it would look fine
    cell.update(tests=[{"ts": 1, "mah": 1900}], ir=[30, 30, 30, 90, 90, 90])
    mgr._health_cache.clear()
    warnings = mgr.plan([{"slot": 0, "cell": "AA01"}], "charge")[0].warnings
    assert "AA01: Nachprüfung empfohlen." in warnings


def test_no_reading_from_nan():
    from types import SimpleNamespace
    assert [_num(SimpleNamespace(state=s)) for s in ("nan", "inf", "-inf", "unavailable", "1.5")] == [None] * 4 + [1.5]


async def test_slots_given_twice(hass, setup, hass_ws_client):
    mgr = setup.runtime_data
    await _poll(hass, setup)
    plans = mgr.plan([{"slot": 0, "model": "AA"}, {"slot": 0, "model": "AA"}], "charge")
    assert [x.ok for x in plans] == [True, False] and "doppelt" in plans[1].reason
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "skyrc_mc3000/plan", "action": "charge", "requests": [{"slot": 0, "model": "AA"}] * 5})
    assert not (await ws.receive_json())["success"]


def test_unsafe_program_values_are_refused():
    model = r.MODELS["AA"]
    for field, value in (("temp_cut_c", 200), ("cycle_count", 256), ("charge_rest_min", 300), ("delta_v_mv", -1)):
        params = r.compute_params(model, 2000, "charge")
        setattr(params, field, value)
        with pytest.raises(ValueError):
            r.validate_params(model, params)
        if not 0 <= value <= 255:  # never cut to a byte (300 °C became 44)
            with pytest.raises(ValueError):
                p.build_profile(1, params)
    assert clean.rules({"temp_cut_c": 200, "cycle_count": "x", "unknown": 1}) == r.DEFAULT_RULES


async def test_damaged_store_loads(hass, setup, hass_storage):
    mgr = setup.runtime_data
    mgr.save_cell("AA01", {})
    mgr.save_cell("AA02", {})
    await mgr.flush()
    key = mgr._store.key
    assert await hass.config_entries.async_unload(setup.entry_id)
    data = hass_storage[key]["data"]
    data["cells"]["AA01"].update(tests=[{"ts": 1}, {"ts": 2, "mah": 1900}], ir=["x", 30], cycles="viel")
    data["cells"]["AA03"] = None
    data["cells"]["ZZ01"] = {"model": "ZZ", "capacity_mah": 1000}
    data["types"].append({"key": "QQ", "chem": "eneloop"})
    data["sessions"] = {"0": {"model": "AA"}, "x": 5}
    data["rules"]["temp_cut_c"] = 200
    data["settings"]["care_intervals"] = []
    data["errors"] = [{"id": "a", "text": "x"}]
    data["plug"] = {"int_wh": None}
    assert await hass.config_entries.async_setup(setup.entry_id)
    await hass.async_block_till_done()
    mgr = setup.runtime_data
    assert sorted(mgr.data["cells"]) == ["AA01", "AA02"] and not mgr.data["sessions"]
    assert mgr.data["cells"]["AA01"]["tests"] == [{"ts": 2, "mah": 1900}] and mgr.data["cells"]["AA01"]["ir"] == [None, 30]
    assert mgr.data["rules"]["temp_cut_c"] == 45
    # set aside, not deleted
    assert set(mgr.data["damaged"]["cells"]) == {"AA03", "ZZ01"} and mgr.data["damaged"]["types"]
    assert mgr.state()["cells"] and mgr.cells_index()


async def test_valid_store_passes_unchanged(hass, setup):
    from copy import deepcopy
    mgr = setup.runtime_data
    mgr.save_cell("AA01", {"note": "x"})
    mgr.data["cells"]["AA01"].update(tests=[{"ts": 1.5, "mah": 1900, "conditions": {}}], ir=[30, None], ir_ts=[1, None],
                                     history=[{"ts": 1}], cycles=3)
    before = deepcopy(mgr.data["cells"])
    assert clean.cells(deepcopy(before)) == (before, {})
    settings = dict(mgr.data["settings"])
    assert clean.settings(settings, manager_module.DEFAULT_SETTINGS) == settings
    assert clean.rules(mgr.data["rules"]) == mgr.data["rules"]
    assert clean.types(mgr.data["types"]) == (mgr.data["types"], [])


async def test_a_type_name_never_controls_the_phone(hass, setup):
    from pytest_homeassistant_custom_component.common import async_mock_service
    calls = async_mock_service(hass, "notify", "mobile_app_test")
    setup.runtime_data._send("Schacht 1: Akku zu heiß", "clear_notification", ["mobile_app_test"])
    await hass.async_block_till_done()
    assert calls[0].data["message"] == "clear_notification."


@pytest.mark.parametrize("how", ["done", "error", "aborted"])
async def test_run_over_while_the_start_is_checked(hass, setup, how):
    """The result names what happened instead of a plain "Gestoppt"."""
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    await _poll(hass, setup)
    real = mgr._verify_loop

    async def ended_first(*args):
        mgr._track(0, None, fake.slots[0])
        sess, st = mgr.data["sessions"][0], fake.slots[0]
        st.status = {"done": p.STATUS_DONE, "error": 128, "aborted": p.STATUS_STANDBY}[how]
        mgr._finish(0, sess, st, error=how == "error", aborted=how == "aborted")
        await real(*args)

    with patch.object(mgr, "_verify_loop", ended_first):
        res = (await mgr.start([{"slot": 0, "model": "AA"}], "charge"))[0]
    assert res["ok"] is (how == "done")
    if how != "done":
        assert res["reason"] not in ("", "Gestoppt")


async def test_one_mute_slot_does_not_cut_the_link(hass, setup):
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    await _poll(hass, setup)
    real, reads = fake.get_status, []

    async def mute(slot):
        reads.append(slot)
        if slot == 1:
            raise TimeoutError
        return await real(slot)

    fake.get_status = mute
    await _wait_for(hass, mgr, lambda: reads.count(1) >= 6)
    assert mgr.connected and fake.connected
    assert reads.count(3) >= 5  # the slots behind it are read as well


async def test_contact_lost_in_the_first_seconds_still_stops(hass, setup):
    """The charger reports "charging" at almost no voltage: never leave it running."""
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    await _poll(hass, setup)
    real = mgr._verify_loop

    async def poll_first(*args):
        mgr.data["sessions"][0]["seen_working"] = True
        fake.slots[0].voltage_mv = 100
        mgr._track(0, None, fake.slots[0])
        assert 0 not in mgr.data["sessions"] and fake.slots[0].is_working
        await real(*args)

    with patch.object(mgr, "_verify_loop", poll_first):
        res = (await mgr.start([{"slot": 0, "model": "AA"}], "charge"))[0]
    assert not res["ok"] and not fake.slots[0].is_working


async def test_stop_without_connection_is_kept(hass, setup):
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    await _poll(hass, setup)
    await mgr.start([{"slot": 0, "model": "AA"}], "charge")
    real = fake.stop

    async def gone(mask):
        raise TimeoutError

    fake.stop = gone
    with pytest.raises(Exception, match="versucht es weiter"):
        await mgr.stop(0)
    assert mgr.data["sessions"][0]["stop_pending"]
    fake.stop = real
    await _wait_for(hass, mgr, lambda: not fake.slots[0].is_working and 0 not in mgr.data["sessions"])
    # started at the charger itself: nothing is kept, so nothing is promised
    fake.stop = gone
    with pytest.raises(Exception, match="Bitte am Lader stoppen"):
        await mgr.stop(1)
    assert 1 not in mgr.data["sessions"]


def _late(mgr, st, **sess):
    return mgr._late_check({"model": "AA", "params": {"chem": 6, "mode": 0, "charge_ma": 700, "discharge_ma": 400}, **sess}, st)


def _st(status, mv, ma, mode=0, chem=6):
    return p.SlotStatus(0, chem, mode, 0, status, 60, mv, ma, 10, 24, None, 0)


async def test_late_check(hass, setup):
    mgr = setup.runtime_data
    charge, discharge = p.STATUS_CHARGE, p.STATUS_DISCHARGE
    assert _late(mgr, _st(charge, 1400, 700)) == (None, True)
    assert _late(mgr, _st(charge, 1400, 200)) == (None, False)  # may still ramp up
    assert _late(mgr, _st(charge, 1400, 200), late_reads=19) == (None, True)
    assert _late(mgr, _st(p.STATUS_PAUSE, 1400, 0)) == (None, False)
    assert "3000 mA statt 700 mA" in _late(mgr, _st(charge, 1400, 3000))[0]
    assert "passt nicht" in _late(mgr, _st(charge, 3600, 700))[0]
    assert "passt nicht" in _late(mgr, _st(charge, 300, 700))[0]
    assert _late(mgr, _st(discharge, 780, 400, mode=1), params={"chem": 6, "mode": 1, "charge_ma": 700, "discharge_ma": 400}, late_reads=19) == (None, True)  # low end of a discharge
    assert _late(mgr, _st(discharge, 1300, 400)) == (None, False)  # _track wants a second reading
    low = {"chem": 6, "mode": 1, "discharge_ma": 400, "discharge_cut_mv": 1000}
    assert "100 mA statt 400 mA" in _late(mgr, _st(discharge, 1250, 100, mode=1), params=low, late_reads=19)[0]
    assert _late(mgr, _st(discharge, 1250, 100, mode=1), params=low, late_reads=5) == (None, False)
    assert _late(mgr, _st(discharge, 1150, 100, mode=1), params=low, late_reads=19) == (None, True)  # close to its end
    keep = {"chem": 0, "mode": 2, "discharge_ma": 700, "charge_cut_mv": 3800, "discharge_cut_mv": 2800}
    for mv, stop in ((4050, True), (3950, False)):  # ends at the storage voltage
        got = _late(mgr, _st(discharge, mv, 200, mode=2, chem=0), model="18", action=r.ACTION_STORAGE, params=keep, late_reads=19)
        assert bool(got[0]) == stop and got[1], got
    assert "Programm" in _late(mgr, _st(charge, 1400, 700, mode=3))[0]
    assert "Programm" in _late(mgr, _st(charge, 1400, 700, chem=0))[0]


async def test_dates_and_damaged_types_kept(hass, setup):
    cell = clean.cell({"model": "AA", "capacity_mah": 2000, "ir": [1, 2, 3], "ir_ts": [5, "x"]})
    assert cell["ir_ts"] == [5, None, None]
    mgr = setup.runtime_data
    mgr._keep_damaged("types", {"0": {"key": "a"}})
    mgr._keep_damaged("types", {"0": {"key": "b"}})
    mgr._keep_damaged("types", {"0": {"key": "b"}})
    assert [t["key"] for t in mgr.data["damaged"]["types"].values()] == ["a", "b"]


async def test_full_charge_then_discharge_counts_for_the_test(hass, setup):
    mgr = setup.runtime_data
    mgr.save_cell("AA01", {})
    with patch.object(r, "charge_cycles", lambda *a: 0):
        cell = await _run(hass, setup, r.ACTION_CYCLE, 1500)
    assert cell["charges_since_test"] == 1


async def _discharge(hass, setup, share):
    """Start a discharge that shows share["now"] of the set current."""
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    fake.slots[0].voltage_mv = 3900
    await _poll(hass, setup)
    read = fake.get_status

    async def slow(slot):
        st = await read(slot)
        if slot == 0 and st.is_working:
            st.current_ma = int(fake.written[0].discharge_ma * share["now"])
        return st

    fake.get_status = slow
    return mgr, fake, (await mgr.start([{"slot": 0, "model": "18"}], r.ACTION_DISCHARGE))[0]


@pytest.mark.parametrize("first", [454 / 700, 0.9])
@pytest.mark.parametrize("later", [1, 3, 0.3])
async def test_discharge_current_rises_slowly(hass, setup, first, later):
    """Public #9: 454 of 700 mA after 14 s is no fault, a wrong current later still is."""
    share = {"now": first}
    mgr, fake, res = await _discharge(hass, setup, share)
    assert res["ok"] and mgr.data["sessions"][0]["unverified"], res
    share["now"] = 1  # the right current may be passed on the way up
    await _poll(hass, setup)
    assert mgr.data["sessions"][0]["unverified"]
    share["now"] = later
    for _ in range(20):
        await _poll(hass, setup)
    if later == 1:
        assert "unverified" not in mgr.data["sessions"][0] and not mgr.data["errors"]
        assert fake.slots[0].status == p.STATUS_DISCHARGE
    else:
        assert "nicht übernommen" in mgr.data["errors"][-1]["text"]
        assert fake.slots[0].status == p.STATUS_STANDBY


async def test_discharge_without_current_is_stopped(hass, setup):
    _mgr, fake, res = await _discharge(hass, setup, {"now": 0})
    assert not res["ok"] and ": 0 mA statt" in res["reason"]
    assert fake.slots[0].status == p.STATUS_STANDBY


async def test_low_discharge_current_at_the_power_limit(hass, setup):
    with patch("custom_components.skyrc_mc3000.manager.POWER_LIMIT_W", 0):
        mgr, _fake, res = await _discharge(hass, setup, {"now": 0.5})
    assert res["ok"] and "unverified" not in mgr.data["sessions"][0]


@pytest.mark.parametrize("status", [p.STATUS_DONE, p.STATUS_STANDBY])
@pytest.mark.parametrize("action,mv,reason", [
    (r.ACTION_DISCHARGE, 1020, "Akku ist schon leer, Entladen nicht nötig"),
    (r.ACTION_DISCHARGE, 1250, "Schacht ist nicht angelaufen"),
    (r.ACTION_TEST, 1020, "Schacht ist nicht angelaufen"),
])
async def test_empty_battery_needs_no_discharge(hass, setup, status, action, mv, reason):
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    fake.slots[0].voltage_mv = mv
    await _poll(hass, setup)

    async def ends_at_once(mask):
        fake.slots[0].status, fake.slots[0].time_s = status, 1

    fake.start = ends_at_once
    res = (await mgr.start([{"slot": 0, "model": "AA"}], action))[0]
    assert not res["ok"] and res["reason"] == f"{reason}. Gestoppt."
    assert not mgr.data["sessions"]
