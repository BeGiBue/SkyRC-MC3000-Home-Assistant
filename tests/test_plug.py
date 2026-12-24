"""Smart plug: switching, energy per run, automatic switch-off, notifications."""

from datetime import timedelta

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed, async_mock_service

from custom_components.skyrc_mc3000 import protocol as p
from custom_components.skyrc_mc3000.const import DOMAIN

from .fake_charger import FakeClient
from .test_integration import _custom, _poll, setup  # noqa: F401 (fixtures)

SW = "switch.lader"
PW = "sensor.lader_leistung"
EN = "sensor.lader_energie"


async def _plug(hass, mgr, **extra):
    hass.states.async_set(SW, "on")
    hass.states.async_set(EN, "1.000", {"unit_of_measurement": "kWh"})
    calls = []

    async def handle(call):
        calls.append(call.service)
        hass.states.async_set(SW, "on" if call.service == "turn_on" else "off")

    hass.services.async_register("switch", "turn_on", handle)
    hass.services.async_register("switch", "turn_off", handle)
    mgr.save_config(None, {"plug_switch": SW, "plug_energy": EN, **extra})
    return calls


async def _charge_done(hass, entry, slot=0, cell="AA01"):
    mgr = entry.runtime_data
    fake = FakeClient.instances[-1]
    res = await mgr.start([{"slot": slot, "cell": cell}], "charge")
    assert res[0]["ok"], res
    await _poll(hass, entry)
    fake.slots[slot].capacity_mah = 1800
    hass.states.async_set(EN, "1.025", {"unit_of_measurement": "kWh"})
    fake.slots[slot].status = p.STATUS_DONE
    await _poll(hass, entry)




async def _later(hass, entry, minutes):
    """Let time pass with full reads of the charger in between."""
    await _poll(hass, entry)
    await _poll(hass, entry)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=minutes))
    await hass.async_block_till_done()


def _off_action(notify):
    return notify[-1].data["data"]["actions"][0]["action"]


async def test_settings_validated(hass, setup):
    mgr = setup.runtime_data
    for bad in ({"plug_switch": "light.x"}, {"plug_switch": 5}, {"notify_url": "lovelace"},
                {"notify_url": "//evil.example"}, {"notify_url": ["x"]}, {"plug_auto_off": "false"},
                {"plug_switch": "switch.mc3000_beeps"}, {"notify_url": "/\\evil.example"},
                {"plug_off_delay_min": True}, {"plug_off_delay_min": 2.5}):
        with pytest.raises(ValueError):
            mgr.save_config(None, bad)
    mgr.save_config(None, {"notify_url": "/dashboard-akkus/laden"})
    assert mgr.data["settings"]["notify_url"] == "/dashboard-akkus/laden"


async def test_energy_and_auto_off(hass, setup):
    mgr = setup.runtime_data
    notify = async_mock_service(hass, "notify", "mobile_app_test")
    calls = await _plug(hass, mgr, plug_auto_off=True, plug_off_delay_min=2,
                        notify_targets=["mobile_app_test"], notify_url="/akkus")
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    await _charge_done(hass, setup)
    entry = mgr.data["cells"]["AA01"]["history"][-1]
    assert entry["energy_wh"] == 25.0
    msg = notify[-1].data
    assert "Wh" not in msg["message"] and "in 2 min ab" in msg["message"]
    assert msg["data"]["url"] == "/akkus" and msg["data"]["clickAction"] == "/akkus"
    assert mgr.state()["plug"]["off_at"]
    await _later(hass, setup, 3)
    assert calls == ["turn_off"]
    assert mgr.state()["plug"]["on"] is False
    with pytest.raises(HomeAssistantError, match="ausgeschaltet"):
        await mgr.start([{"slot": 0, "cell": "AA01"}], "charge")


async def test_waits_for_a_fresh_read(hass, setup):
    mgr = setup.runtime_data
    calls = await _plug(hass, mgr, plug_auto_off=True, plug_off_delay_min=0)
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    await _charge_done(hass, setup)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=5))
    await hass.async_block_till_done()
    assert calls == []  # no read of all slots since the plan yet
    await _poll(hass, setup)
    await _later(hass, setup, 2)
    assert calls == ["turn_off"]


async def test_no_auto_off_while_running(hass, setup):
    mgr = setup.runtime_data
    calls = await _plug(hass, mgr, plug_auto_off=True)
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    mgr.save_cell("1801", {})
    assert (await mgr.start([{"slot": 1, "cell": "1801"}], "charge"))[0]["ok"]
    await _charge_done(hass, setup)
    assert mgr.plug.off_at is None
    entry = mgr.data["cells"]["AA01"]["history"][-1]
    assert entry.get("energy_shared"), entry  # slot 2 was running too
    await _later(hass, setup, 10)
    assert calls == []


async def _error_in_slot0(hass, setup, notify, also_slot1=False):
    mgr = setup.runtime_data
    fake = FakeClient.instances[-1]
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    mgr.save_cell("1801", {})
    if also_slot1:
        assert (await mgr.start([{"slot": 1, "cell": "1801"}], "charge"))[0]["ok"]
    assert (await mgr.start([{"slot": 0, "cell": "AA01"}], "charge"))[0]["ok"]
    await _poll(hass, setup)
    fake.slots[0].status = 0x84  # an error code
    await _poll(hass, setup)
    return fake


async def test_old_button_does_not_cut_a_new_run(hass, setup):
    mgr = setup.runtime_data
    notify = async_mock_service(hass, "notify", "mobile_app_test")
    calls = await _plug(hass, mgr, notify_targets=["mobile_app_test"])
    fake = await _error_in_slot0(hass, setup, notify)
    action = _off_action(notify)
    fake.slots[0].status = p.STATUS_STANDBY
    await _poll(hass, setup)
    for o in mgr.data["plug"]["offers"].values():
        o["ts"] -= 10
    assert (await mgr.start([{"slot": 0, "cell": "AA01"}], "charge"))[0]["ok"]
    hass.bus.async_fire("mobile_app_notification_action", {"action": action})
    await hass.async_block_till_done()
    assert calls == [] and "bleibt an" in notify[-1].data["title"]
    hass.bus.async_fire("mobile_app_notification_action", {"action": "SKYRC_MC3000_OFF_other_1"})
    await hass.async_block_till_done()
    assert calls == []


async def test_power_cut_ends_runs(hass, setup):
    mgr = setup.runtime_data
    await _plug(hass, mgr)
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    assert (await mgr.start([{"slot": 0, "cell": "AA01"}], "charge"))[0]["ok"]
    await _poll(hass, setup)
    hass.states.async_set(SW, "off")
    await hass.async_block_till_done()
    assert not mgr.data["sessions"] and not mgr.statuses
    entry = mgr.data["cells"]["AA01"]["history"][-1]
    assert entry["result"] == "aborted" and "Steckdose" in entry["note"]


async def test_changed_plug_cancels_pending_off(hass, setup):
    mgr = setup.runtime_data
    calls = await _plug(hass, mgr, plug_auto_off=True, plug_off_delay_min=2)
    hass.states.async_set("switch.kuehlschrank", "on")
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    await _charge_done(hass, setup)
    assert mgr.plug.off_at
    mgr.save_config(None, {"plug_switch": "switch.kuehlschrank"})
    await _later(hass, setup, 3)
    assert calls == []


async def test_energy_from_power_sensor(hass, setup):
    mgr = setup.runtime_data
    hass.states.async_set(PW, "20", {"unit_of_measurement": "W"})
    mgr.save_config(None, {"plug_power": PW})
    plug = mgr.plug
    t0 = plug._last_power[0]
    plug._integrate(t0 + 1800, 40.0)  # 30 min at 20 W
    assert plug.energy_wh() == pytest.approx(10.0, abs=0.1)
    hass.states.async_set(PW, "5", {"unit_of_measurement": "mW"})
    assert plug._power_w() == pytest.approx(0.005)
    hass.states.async_set(PW, "5", {"unit_of_measurement": "MW"})
    assert plug._power_w() is None  # mega watt is no charger
    hass.states.async_set(PW, "5", {"unit_of_measurement": "PS"})
    assert plug._power_w() is None
    assert mgr.data["plug"]["int_wh"] > 0  # stored, survives a restart


async def test_switch_on_from_card(hass, setup, hass_ws_client):
    mgr = setup.runtime_data
    calls = await _plug(hass, mgr)
    hass.states.async_set(SW, "off")
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/plug", "entry_id": setup.entry_id, "on": True})
    assert (await ws.receive_json())["success"]
    assert calls == ["turn_on"] and mgr.state()["plug"]["on"] is True


async def test_off_only_after_all_slots_and_saved(hass, setup):
    mgr = setup.runtime_data
    fake = FakeClient.instances[-1]
    calls = await _plug(hass, mgr, plug_auto_off=True, plug_off_delay_min=0)
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    mgr.save_cell("1801", {})
    assert (await mgr.start([{"slot": 1, "cell": "1801"}], "charge"))[0]["ok"]
    await _charge_done(hass, setup)  # slot 1 done, slot 2 still charging
    await _later(hass, setup, 1)
    assert calls == [] and mgr.plug.off_at is None

    # last slot done, but saving fails: the charger stays on
    async def broken():
        raise OSError("disk full")

    real = mgr.flush
    mgr.flush = broken
    fake.slots[1].status = p.STATUS_DONE
    await _poll(hass, setup)
    await _later(hass, setup, 2)
    assert calls == []

    # saving works again: the next check switches off
    mgr.flush = real
    await _later(hass, setup, 3)
    await _later(hass, setup, 4)
    assert calls == ["turn_off"]
    li = next(c for c in mgr.data["cells"].values() if c["model"] == "18")
    assert li["history"][-1]["result"] == "done"


async def test_button_void_after_power_cycle(hass, setup):
    mgr = setup.runtime_data
    notify = async_mock_service(hass, "notify", "mobile_app_test")
    calls = await _plug(hass, mgr, notify_targets=["mobile_app_test"])
    await _error_in_slot0(hass, setup, notify)
    action = _off_action(notify)
    for o in mgr.data["plug"]["offers"].values():
        o["ts"] -= 10
    hass.states.async_set(SW, "off")
    hass.states.async_set(SW, "on")
    await hass.async_block_till_done()
    hass.bus.async_fire("mobile_app_notification_action", {"action": action})
    await hass.async_block_till_done()
    assert calls == []


async def test_enabling_auto_off_later_does_not_switch_off(hass, setup):
    mgr = setup.runtime_data
    calls = await _plug(hass, mgr)
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    await _charge_done(hass, setup)
    mgr.save_config(None, {"plug_auto_off": True, "plug_off_delay_min": 0})
    await _later(hass, setup, 2)
    assert calls == []


async def test_milliwatt_hours(hass, setup):
    mgr = setup.runtime_data
    hass.states.async_set(EN, "5000", {"unit_of_measurement": "mWh"})
    mgr.save_config(None, {"plug_energy": EN})
    assert mgr.plug.energy_wh() == pytest.approx(5.0)


async def test_no_pending_stop_without_power(hass, setup):
    mgr = setup.runtime_data
    fake = FakeClient.instances[-1]
    await _plug(hass, mgr)
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    assert (await mgr.start([{"slot": 0, "cell": "AA01"}], "charge"))[0]["ok"]

    async def gone(*a):
        raise TimeoutError

    fake.get_status = gone
    fake.stop = gone
    hass.states.async_set(SW, "off")
    await hass.async_block_till_done()
    await mgr.stop(0)  # confirmed without asking the dead charger
    assert not mgr.data["sessions"]


async def test_error_offers_off_and_auto_off_follows(hass, setup):
    mgr = setup.runtime_data
    notify = async_mock_service(hass, "notify", "mobile_app_test")
    calls = await _plug(hass, mgr, plug_auto_off=True, plug_off_delay_min=10, notify_targets=["mobile_app_test"])
    await _error_in_slot0(hass, setup, notify)
    msg = notify[-1].data
    assert msg["title"].startswith("Schacht 1: ") and msg["data"]["actions"]
    assert msg["message"] == "AA01 · Aus in 10 min. Sofort: lange drücken"
    assert msg["data"]["push"]["interruption-level"] == "time-sensitive"
    assert mgr.state()["plug"]["off_at"]  # also after an error
    hass.bus.async_fire("mobile_app_notification_action", {"action": _off_action(notify)})
    await hass.async_block_till_done()
    assert calls == ["turn_off"]  # right away from the button


async def test_auto_off_after_error_waits_for_all_slots(hass, setup):
    mgr = setup.runtime_data
    notify = async_mock_service(hass, "notify", "mobile_app_test")
    calls = await _plug(hass, mgr, plug_auto_off=True, plug_off_delay_min=0, notify_targets=["mobile_app_test"])
    fake = await _error_in_slot0(hass, setup, notify, also_slot1=True)
    assert notify[-1].data["message"] == "AA01 · Schacht 2 lädt noch. Ausschalten: lange drücken"
    assert notify[-1].data["data"]["actions"]
    await _later(hass, setup, 2)
    assert calls == []  # slot 2 still charging
    fake.slots[1].status = p.STATUS_DONE
    await _poll(hass, setup)
    await _later(hass, setup, 2)
    assert calls == ["turn_off"]


async def test_planned_off_survives_restart(hass, setup):
    mgr = setup.runtime_data
    calls = await _plug(hass, mgr, plug_auto_off=True, plug_off_delay_min=2)
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    await _charge_done(hass, setup)
    assert mgr.plug.off_at
    await mgr.flush()
    assert await hass.config_entries.async_reload(setup.entry_id)
    await hass.async_block_till_done()
    assert setup.runtime_data.plug.off_at
    await _later(hass, setup, 3)
    assert calls == ["turn_off"]


async def test_connection_loss_is_reported(hass, setup):
    mgr = setup.runtime_data
    fake = FakeClient.instances[-1]
    notify = async_mock_service(hass, "notify", "mobile_app_test")
    await _plug(hass, mgr, notify_targets=["mobile_app_test"])
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    assert (await mgr.start([{"slot": 0, "cell": "AA01"}], "charge"))[0]["ok"]
    fake.connected = False
    mgr._check_lost()
    assert not notify
    mgr._lost_since -= 200
    mgr._check_lost()
    mgr._check_lost()
    await hass.async_block_till_done()
    assert len(notify) == 1
    assert notify[0].data["title"] == "Ladegerät nicht erreichbar"
    assert notify[0].data["message"] == "Seit 3 min · Schacht 1 lief noch. Ausschalten: lange drücken"
    assert notify[0].data["data"]["actions"]
    fake.connected = True
    mgr._check_lost()
    assert mgr._lost_since is None


async def test_error_kept_until_confirmed(hass, setup, hass_ws_client):
    mgr = setup.runtime_data
    notify = async_mock_service(hass, "notify", "mobile_app_test")
    await _plug(hass, mgr, notify_targets=["mobile_app_test"])
    await _error_in_slot0(hass, setup, notify)
    await mgr.flush()
    assert await hass.config_entries.async_reload(setup.entry_id)
    await hass.async_block_till_done()
    mgr = setup.runtime_data
    errs = [b for b in mgr.state()["banners"] if b["kind"] == "error"]
    assert len(errs) == 1 and "Schacht 1" in errs[0]["text"]
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/banner_dismiss", "entry_id": setup.entry_id, "banner_id": errs[0]["id"]})
    assert (await ws.receive_json())["success"]
    assert not mgr.data["errors"]


async def test_program_suggestion(hass, setup):
    mgr = setup.runtime_data
    mgr.save_cell("AA01", {})
    idx = mgr.cells_index()
    code = next(iter(idx))
    assert idx[code]["suggest"] == "test"  # never tested
    assert idx[code]["suggest_why"] == "noch nie getestet"
    mgr.data["cells"][code]["tests"] = [{"ts": __import__("time").time(), "mah": 1900}]
    assert mgr.cells_index()[code]["suggest"] == "charge"
    assert mgr.cells_index()[code]["suggest_why"] == ""
    mgr.data["cells"][code]["tests"][0]["ts"] -= 400 * 86400  # overdue
    assert mgr.cells_index()[code]["suggest"] == "test"
    assert mgr.cells_index()[code]["suggest_why"].startswith("Test fällig seit ")


async def test_lost_button_void_after_reconnect(hass, setup):
    mgr = setup.runtime_data
    fake = FakeClient.instances[-1]
    notify = async_mock_service(hass, "notify", "mobile_app_test")
    calls = await _plug(hass, mgr, notify_targets=["mobile_app_test"])
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    assert (await mgr.start([{"slot": 0, "cell": "AA01"}], "charge"))[0]["ok"]
    fake.connected = False
    mgr._check_lost()
    mgr._lost_since -= 200
    mgr._check_lost()
    action = _off_action(notify)
    fake.connected = True
    mgr._check_lost()  # back: the button is void
    hass.bus.async_fire("mobile_app_notification_action", {"action": action})
    await hass.async_block_till_done()
    assert calls == [] and mgr.data["sessions"]


async def test_units_lowercase(hass, setup):
    mgr = setup.runtime_data
    hass.states.async_set(PW, "20", {"unit_of_measurement": "w"})
    hass.states.async_set(EN, "2", {"unit_of_measurement": "kwh"})
    mgr.save_config(None, {"plug_power": PW, "plug_energy": EN})
    assert mgr.plug._power_w() == 20
    assert mgr.plug.energy_wh() == 2000
    hass.states.async_set(PW, "20", {"unit_of_measurement": "mw"})
    assert mgr.plug._power_w() is None  # milli or mega? unclear


async def test_plug_off_at_startup_keeps_runs(hass, setup):
    mgr = setup.runtime_data
    await _plug(hass, mgr)
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    assert (await mgr.start([{"slot": 0, "cell": "AA01"}], "charge"))[0]["ok"]
    hass.states.async_remove(SW)
    hass.states.async_set(SW, "off")  # None -> off, as while a plug integration starts
    await hass.async_block_till_done()
    assert mgr.data["sessions"]


async def test_chemistry_switched_off(hass, setup):
    mgr = setup.runtime_data
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    with pytest.raises(ValueError):
        mgr.save_config(None, {"chemistries": []})
    with pytest.raises(ValueError):
        mgr.save_config(None, {"chemistries": ["xx"]})
    mgr.save_config(None, {"chemistries": ["li"]})
    st = mgr.state()
    aa = next(m for m in st["models"] if m["key"] == "AA")
    assert aa["actions"] == [] and "abgeschaltet" in aa["off"]
    plans = mgr.plan([{"slot": 0, "cell": "AA01"}], "charge")
    assert not plans[0].ok and "abgeschaltet" in plans[0].reason
    with pytest.raises(ValueError):
        mgr.save_cell("AA02", {})  # no new cells of a switched-off chemistry
    mgr.save_cell("AA01", {"note": "bleibt"})  # existing ones can be edited
    with pytest.raises(ValueError):
        mgr.save_types(mgr.data["types"] + [{"key": "NEU", "label": "Neu", "chem": "eneloop", "mah": 2000}])


async def test_overlap_warning_and_new_chemistries(hass, setup):
    from custom_components.skyrc_mc3000 import rules as r

    mgr = setup.runtime_data
    fake = FakeClient.instances[-1]
    await _poll(hass, setup)
    mgr.save_cell("1801", {})
    # only NiMH and Li-Ion: no overlap at 3.71 V, no warning
    plans = mgr.plan([{"slot": 1, "cell": "1801"}], "charge")
    assert plans[0].ok and not any(w.startswith("Achtung") for w in plans[0].warnings)
    mgr.save_config(None, {"chemistries": ["ni", "li", "naion", "life"]})
    plans = mgr.plan([{"slot": 1, "cell": "1801"}], "charge")
    w = plans[0].warnings[0]
    assert plans[0].ok and w.startswith("Achtung") and "Na-Ion" in w
    # every new chemistry computes valid default profiles
    for key, c in r.CHEMISTRIES.items():
        m = r.BatteryModel("T" + key, c.label, c.family, 0, 2000, chemistry=key)
        for a in c.actions:
            r.compute_params(m, 2000, a)


async def test_emergency(hass, setup, hass_ws_client):
    from .test_integration import _restart

    mgr = setup.runtime_data
    calls = await _plug(hass, mgr)
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    assert (await mgr.start([{"slot": 0, "cell": "AA01"}], "charge"))[0]["ok"]
    await _poll(hass, setup)
    ws = await hass_ws_client(hass)
    revision = mgr.plug.emergency_revision
    msg = {"type": f"{DOMAIN}/emergency", "entry_id": setup.entry_id, "action": "cut",
           "switch": SW, "revision": revision}
    await ws.send_json(dict(msg, id=1, confirmed=False))
    assert not (await ws.receive_json())["success"] and not calls
    async with mgr.start_lock:
        await ws.send_json(dict(msg, id=2, confirmed=True))
        result = await ws.receive_json()
        assert result["success"], result
    assert calls == ["turn_off"] and mgr.plug.locked
    assert mgr.data["cells"]["AA01"]["history"][-1]["result"] == "aborted"
    with pytest.raises(HomeAssistantError):
        await mgr.plug.emergency("cut", SW, revision)
    await _restart(hass, setup)
    mgr = setup.runtime_data
    assert mgr.plug.locked
    with pytest.raises(HomeAssistantError):
        await mgr.plug.turn(True)
    with pytest.raises(HomeAssistantError):
        await mgr.start([], "charge")
    with pytest.raises(ValueError):
        mgr.save_config(None, {"plug_switch": "switch.other"})
    await mgr.plug.emergency("unlock", SW, mgr.plug.emergency_revision)
    assert not mgr.plug.locked and mgr.plug.is_off and calls == ["turn_off"]


async def test_emergency_no_feedback(hass, setup):
    mgr = setup.runtime_data
    plug = mgr.plug
    with pytest.raises(HomeAssistantError):
        await plug.emergency("cut", SW, plug.emergency_revision)
    await _plug(hass, mgr)

    async def fail(call):
        raise HomeAssistantError("offline")

    hass.services.async_register("switch", "turn_off", fail)
    with pytest.raises(HomeAssistantError, match="nicht bestätigt"):
        await plug.emergency("cut", SW, plug.emergency_revision)
    assert plug.locked and plug.view()["on"]
    with pytest.raises(HomeAssistantError):
        await plug.emergency("unlock", SW, plug.emergency_revision)
    hass.states.async_set(SW, "off")
    await hass.async_block_till_done()
    assert plug.locked and plug.is_off


async def test_emergency_parallel_and_timeout(hass, setup, monkeypatch):
    import asyncio

    mgr = setup.runtime_data
    await _plug(hass, mgr)
    plug = mgr.plug
    sent = asyncio.Event()
    calls = []

    async def silent(call):
        calls.append(call.service)
        sent.set()

    hass.services.async_register("switch", "turn_off", silent)
    monkeypatch.setattr("custom_components.skyrc_mc3000.plug.EMERGENCY_TIMEOUT", 0.1)
    rev = plug.emergency_revision
    task = hass.async_create_task(plug.emergency("cut", SW, rev))
    await sent.wait()
    assert plug.view()["emergency_busy"]
    with pytest.raises(HomeAssistantError):
        await plug.emergency("cut", SW, rev)
    with pytest.raises(HomeAssistantError):
        await plug.turn(True)
    with pytest.raises(HomeAssistantError, match="nicht bestätigt"):
        await task
    assert calls == ["turn_off"] and plug.locked
    calls = await _plug(hass, mgr)
    await plug.emergency("cut", SW, plug.emergency_revision)
    assert calls == ["turn_off"] and plug.is_off
    hass.states.async_set(SW, "on")
    await hass.async_block_till_done()
    assert plug.locked and not plug.is_off


async def test_emergency_storage_failure(hass, setup, monkeypatch):
    mgr = setup.runtime_data
    calls = await _plug(hass, mgr)

    async def fail():
        raise OSError("disk")

    monkeypatch.setattr(mgr, "_save_main", fail)
    with pytest.raises(OSError):
        await mgr.plug.emergency("cut", SW, mgr.plug.emergency_revision)
    assert calls == ["turn_off"] and mgr.plug.locked
    assert mgr.plug.view()["emergency_save_failed"]
    with pytest.raises(OSError):
        await mgr.plug.emergency("unlock", SW, mgr.plug.emergency_revision)
    assert mgr.plug.locked
    monkeypatch.undo()


async def test_emergency_while_turning_on(hass, setup):
    import asyncio

    mgr = setup.runtime_data
    plug = mgr.plug
    calls = await _plug(hass, mgr)
    hass.states.async_set(SW, "off")
    sent, resume = asyncio.Event(), asyncio.Event()

    async def delayed(call):
        sent.set()
        await resume.wait()
        hass.states.async_set(SW, "on")

    hass.services.async_register("switch", "turn_on", delayed)
    task = hass.async_create_task(plug.turn(True))
    await sent.wait()
    await plug.emergency("cut", SW, plug.emergency_revision)
    assert calls == ["turn_off"] and plug.view()["emergency_pending_on"]
    with pytest.raises(HomeAssistantError):
        await plug.emergency("unlock", SW, plug.emergency_revision)
    resume.set()
    with pytest.raises(HomeAssistantError):
        await task
    assert calls == ["turn_off", "turn_off"] and plug.is_off and plug.locked
    assert not plug.view()["emergency_pending_on"]


async def test_emergency_failed_relock(hass, setup, monkeypatch):
    mgr = setup.runtime_data
    await _plug(hass, mgr)
    plug = mgr.plug
    await plug.emergency("cut", SW, plug.emergency_revision)

    async def save():
        if plug.is_off:
            hass.states.async_set(SW, "on")
        else:
            raise OSError("disk")

    monkeypatch.setattr(mgr, "_save_main", save)
    with pytest.raises(OSError):
        await plug.emergency("unlock", SW, plug.emergency_revision)
    assert plug.locked and plug.view()["emergency_save_failed"]
    monkeypatch.undo()


async def test_programs(hass, setup):
    from custom_components.skyrc_mc3000 import protocol as pr
    from custom_components.skyrc_mc3000 import rules as r

    mgr = setup.runtime_data
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    aa = r.MODELS["AA"]
    bi = r.compute_params(aa, 2000, "breakin")
    assert bi.mode == pr.Mode.STORAGE and bi.charge_ma == 200 and bi.discharge_ma == 400
    assert bi.capacity_mah == 2000 and bi.time_limit_min == 0 and bi.discharge_cut_mv == 1000
    cy = r.compute_params(aa, 2000, "cycle", {**r.DEFAULT_RULES, "cycle_count": 5, "cycle_mode": 0})
    assert cy.mode == pr.Mode.CYCLE and cy.cycle_count == 5 and cy.cycle_mode == 0
    dis = r.compute_params(r.MODELS["18"], 3000, "discharge")
    assert dis.mode == pr.Mode.DISCHARGE and dis.discharge_cut_mv == 3000
    assert "breakin" not in r.actions_for(r.MODELS["18"])  # nickel cells only
    assert r.cycle_steps(1, 3) == list("CDCDCDC")  # 3 x C>D>C: 7 routines
    assert r.cycle_steps(0, 2) == list("CDCD") and r.cycle_steps(3, 1) == list("DCD")
    keys = [a["key"] for a in next(m for m in mgr.state()["models"] if m["key"] == "AA")["actions"]]
    assert keys[-3:] == ["discharge", "cycle", "breakin"]  # new programs come last


def test_ends_empty():
    from custom_components.skyrc_mc3000 import rules as r

    assert r.ends_empty("discharge", {}) and not r.ends_empty("charge", {})
    assert r.ends_empty("breakin", {"cycle_mode": 1})  # D>C>D per norm
    assert not r.ends_empty("breakin", {"cycle_mode": 0})
    assert not r.ends_empty("cycle", {"cycle_mode": 1, "cycle_count": 3})
    assert r.ends_empty("cycle", {"cycle_mode": 0, "cycle_count": 2})
    assert r.DEFAULT_RULES["breakin_mode"] == 1


def test_breakin_norm_and_counting():
    from custom_components.skyrc_mc3000 import rules as r

    aa = r.MODELS["AA"]
    bi = r.compute_params(aa, 1900, "breakin", None, {"charge_ma": 1900, "discharge_ma": 1500, "discharge_cut_mv": 900})
    assert (bi.charge_ma, bi.discharge_ma, bi.discharge_cut_mv) == (190, 380, 900)  # currents per norm
    assert r.capacity_for("breakin", 1700, 1900) == 1900 and r.capacity_for("charge", 1700, 1900) == 1700
    assert "ohne Zeitlimit" in r.params_summary(bi, "breakin") and "28 h" in r.params_summary(bi, "breakin")
    assert "breakin" not in r.actions_for(r.MODELS["18"])
    assert tuple(r.CHEMISTRIES["ram"].actions) == ("charge", "fast")
    # charge cycles: 20 % of the rated capacity
    assert r.charge_cycles("charge", {}, 380, 1900) == 1 and r.charge_cycles("charge", {}, 379, 1900) == 0
    assert r.charge_cycles("discharge", {}, 0, 1900) == 0
    assert r.charge_cycles("cycle", {"cycle_mode": 1, "cycle_count": 3}, 1900, 1900) == 3
    assert r.charge_cycles("breakin", {"cycle_mode": 1}, 190, 1900) == 1
    assert r.charge_cycles("test", {}, 1900, 1900) == 1


async def test_own_programs_f13(hass, setup):
    from custom_components.skyrc_mc3000 import rules as r

    mgr = setup.runtime_data
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    std = r.actions_for(r.MODELS["AA"])
    assert r.programs_for(r.MODELS["AA"]) == std  # no own programs: all standards
    types = mgr.types_view()
    aa = next(t for t in types if t["key"] == "AA")
    tpl = next(f for f in aa["functions"] if f["key"] == "charge")["template"]
    aa["programs"] = {"charge": {"name": "Eneloop sanft", "values": {**tpl, "rate_c": 0.2}}, "test": {"std": True}}
    mgr.save_types([{k: v for k, v in t.items() if k not in ("used", "functions", "chemistry")} for t in types])
    m = r.MODELS["AA"]
    assert r.programs_for(m) == ("charge", "test")  # only own + adopted (variant B)
    assert r.programs_for(m, own=False) == std  # without a number: standards
    model = next(x for x in mgr.state()["models"] if x["key"] == "AA")
    assert [a["label"] for a in model["actions"]] == ["Eneloop sanft", "Kapazitätstest"]
    assert len(model["std_actions"]) == len(std)
    p = r.program_params(m, 1900, "charge")
    assert p.charge_ma == 400  # 0.2 C of 1900 rounded to 50 mA
    # changing the standard program leaves the own one alone
    mgr.save_config({"ni_charge_c": 0.4}, None)
    assert r.program_params(m, 1900, "charge").charge_ma == 400
    assert r.program_params(m, 1900, "charge", mgr.data["rules"], own=False).charge_ma == 750
    plans = mgr.plan([{"slot": 0, "cell": "AA01"}], "turbo")
    assert not plans[0].ok and "nicht vorgesehen" in plans[0].reason
    plans = mgr.plan([{"slot": 0, "model": "AA"}], "turbo")  # no number: standard programs
    assert "nicht vorgesehen" not in plans[0].reason
    plans = mgr.plan([{"slot": 0, "cell": "AA01"}], "charge")
    assert plans[0].to_dict()["action_label"] == "Eneloop sanft"
    with pytest.raises(ValueError, match="Namen"):
        r.validate_programs(m, {"charge": {"name": "", "values": tpl}})
    with pytest.raises(ValueError, match="zwischen"):
        r.validate_programs(m, {"charge": {"name": "x", "values": {**tpl, "rate_c": 9}}})
    with pytest.raises(ValueError, match="gibt es für diese Akkuchemie nicht"):
        r.validate_programs(m, {"storage": {"std": True}})


async def test_override_backup(hass, setup):
    mgr = setup.runtime_data
    mgr.save_cell("AA01", {})
    mgr.data["cells"]["AA01"]["overrides"] = {"charge": {"charge_ma": 700}}
    mgr._backup_overrides()
    assert "overrides" not in mgr.data["cells"]["AA01"]
    rows = mgr.override_backup_view()
    assert rows == [{"code": "AA01", "model": "AA", "capacity_mah": mgr.data["cells"]["AA01"]["capacity_mah"],
                     "action": "charge", "action_label": "Schonend laden", "values": {"charge_ma": 700}}]
    mgr._backup_overrides()  # nothing new, backup kept
    assert len(mgr.override_backup_view()) == 1
    mgr.override_backup_clear()
    assert mgr.override_backup_view() == []


async def test_program_order_f14(hass, setup):
    from custom_components.skyrc_mc3000 import rules as r

    mgr = setup.runtime_data
    aa = next(x for x in mgr.state()["models"] if x["key"] == "AA")
    keys = [a["key"] for a in aa["actions"]]
    assert keys[:4] == ["charge", "fast", "turbo", "test"]  # existing programs in front
    assert {a["key"] for a in aa["actions"] if a["more"]} == {"discharge", "cycle", "breakin"}
    mgr.save_config(None, {"program_order": {"ni": {"order": ["test", "charge"], "hidden": ["turbo"]}}})
    aa = next(x for x in mgr.state()["models"] if x["key"] == "AA")
    assert [a["key"] for a in aa["actions"]][:2] == ["test", "charge"]
    assert [a["key"] for a in aa["actions"] if a["more"]] == ["turbo"]
    with pytest.raises(ValueError, match="mindestens ein Programm"):
        mgr.save_config(None, {"program_order": {"ni": {"hidden": list(r.CHEMISTRIES["ni"].actions)}}})
    with pytest.raises(ValueError):
        mgr.save_config(None, {"program_order": {"xx": {}}})


async def test_review_fixes_f13(hass, setup):
    from custom_components.skyrc_mc3000 import rules as r

    mgr = setup.runtime_data
    await _poll(hass, setup)
    # the type's test end is a hard limit for own programs
    types = mgr.types_view()
    t18 = next(t for t in types if t["key"] == "18")
    t18["test_cut_mv"] = 2750
    mgr.save_types([{k: v for k, v in t.items() if k not in ("used", "functions", "chemistry")} for t in types])
    m = r.MODELS["18"]
    f = next(x for x in r.program_fields(m, "discharge") if x["key"] == "discharge_cut_mv")
    assert f["min"] == 2750
    with pytest.raises(ValueError, match="zwischen"):
        r.validate_programs(m, {"discharge": {"name": "tief", "values": {"test_c": 0.2, "discharge_cut_mv": 2500}}})
    # break-in: 0.9-1.1 V around the norm
    aa = r.MODELS["AA"]
    f = next(x for x in r.program_fields(aa, "breakin") if x["key"] == "discharge_cut_mv")
    assert (f["min"], f["max"]) == (900, 1100)
    assert r.program_template(aa, "breakin")["discharge_cut_mv"] == 1000
    tpl = r.program_template(aa, "charge")
    assert "datasheet" not in r.validate_programs(aa, {"charge": {"name": "x", "values": tpl, "datasheet": "https://x"}})["charge"]
    # no capacity test offered: no test reminder or suggestion
    mgr.save_cell("AA01", {})
    types = mgr.types_view()
    t = next(x for x in types if x["key"] == "AA")
    t["programs"] = {"charge": {"name": "nur laden", "values": tpl}}
    mgr.save_types([{k: v for k, v in x.items() if k not in ("used", "functions", "chemistry")} for x in types])
    due = mgr.next_due(mgr.data["cells"]["AA01"])
    assert due["test_ts"] is None and due["test_charges_left"] is None
    assert mgr.cells_index()["AA01"]["suggest"] == "charge"
    assert not [x for x in mgr.reminders() if x["kind"] == "test"]
    # F14: duplicates are removed, bad lists refused in German
    assert r.check_program_order({"ni": {"order": ["test", "test"], "hidden": []}})["ni"]["order"] == ["test"]
    with pytest.raises(ValueError, match="ungültige Liste"):
        r.check_program_order({"ni": {"order": "test"}})


def test_template_uses_type_test_end():
    from custom_components.skyrc_mc3000 import rules as r

    m = r.MODELS["18"]
    std = r.program_params(m, 3000, "test", own=False).discharge_cut_mv
    assert r.program_template(m, "test")["discharge_cut_mv"] == std


def test_own_term_current_is_sent_as_entered():
    from custom_components.skyrc_mc3000 import rules as r

    m = r._model_from({"key": "Sam30Q", "label": "Samsung 30Q", "chem": "liion", "mah": 3000, "max_ma": 3000,
                       "test_cut_mv": 2600})
    tpl = r.program_template(m, "turbo")
    assert tpl["term_ma"] == 300  # what the standard sends at 3 A: one tenth
    m = r._model_from({"key": "Sam30Q", "label": "Samsung 30Q", "chem": "liion", "mah": 3000, "max_ma": 3000,
                       "test_cut_mv": 2600, "programs": {"turbo": {"name": "Schnell 30Q", "values": {**tpl, "term_ma": 100}}}})
    assert r.program_params(m, 3000, "turbo").charge_term_ma == 100  # datasheet rapid cut-off
    assert r.program_params(m, 3000, "turbo", own=False).charge_term_ma == 300  # standard unchanged


async def test_breakin_limits_and_storage_hint(hass, setup):
    import time

    from custom_components.skyrc_mc3000 import rules as r

    small = r._model_from({"key": "AAA3", "label": "AAA 300", "chem": "nimh", "mah": 300})
    assert "breakin" not in r.programs_for(small) and "500 mAh" in r.breakin_possible(small)
    low = r._model_from({"key": "AAx", "label": "AA low", "chem": "nimh", "mah": 2000, "max_ma": 150})
    assert "breakin" not in r.programs_for(low)
    # a type with a low current limit can be saved again (no break-in check)
    mgr = setup.runtime_data
    types = mgr.types_view()
    t = next(x for x in types if x["key"] == "AA")
    t["max_ma"] = 150
    mgr.save_types([{k: v for k, v in x.items() if k not in ("used", "functions", "chemistry")} for x in types])
    assert "breakin" not in r.programs_for(r.MODELS["AA"])
    assert "breakin" not in [f["key"] for f in next(x for x in mgr.types_view() if x["key"] == "AA")["functions"]]
    assert r.breakin_possible(r.MODELS["AAP"]) == ""  # normal Eneloop Pro type keeps break-in


async def test_storage_hint_kept_after_discharge(hass, setup):
    import time

    from custom_components.skyrc_mc3000 import protocol as pr

    mgr = setup.runtime_data
    mgr.save_cell("1801", {})
    later = mgr.data["care"].setdefault("later", {})
    later["idle:1801"] = time.time() + 86400
    st = pr.SlotStatus(1, 0, 3, 0, pr.STATUS_DONE if hasattr(pr, "STATUS_DONE") else 4, 3600, 3000, 0, 2500, 24, None, 0)
    sess = {"action": "discharge", "cell": "1801", "model": "18", "params": {}, "started": time.time() - 3600}
    mgr.data["sessions"][1] = sess
    mgr._finish(1, sess, st, error=False)
    assert "idle:1801" in mgr.data["care"]["later"]  # the cell was emptied, not charged


def test_breakin_cell_nominal_does_not_block_saving():
    from custom_components.skyrc_mc3000 import rules as r

    m = r._model_from({"key": "AAx", "label": "AA", "chem": "nimh", "mah": 1900, "max_ma": 200})
    assert "breakin" in r.programs_for(m)
    assert "breakin" not in r.programs_for_cell(m, 2500)  # 250 mA > 200 mA limit
    assert "breakin" in r.programs_for_cell(m, 1900)


async def test_breakin_note_in_types_view(hass, setup):
    mgr = setup.runtime_data
    types = mgr.types_view()
    t = next(x for x in types if x["key"] == "AA")
    assert t["breakin_note"] == ""
    t["mah"] = 400
    mgr.save_types([{k: v for k, v in x.items() if k not in ("used", "functions", "chemistry", "breakin_note")} for x in types])
    t = next(x for x in mgr.types_view() if x["key"] == "AA")
    assert "500 mAh" in t["breakin_note"]
    assert next(x for x in mgr.types_view() if x["key"] == "18")["breakin_note"] == ""  # Li: no break-in at all


def test_discovery_needs_service_and_part_number_or_name():
    from types import SimpleNamespace

    from custom_components.skyrc_mc3000.config_flow import _is_mc3000

    ffe0 = ["0000ffe0-0000-1000-8000-00805f9b34fb"]
    # advertisement of a real MC3000 (name missing, id = last address bytes)
    raw = bytes([0x5B, 0xCF, 0xE5, 0xE0]) + b"100083" + bytes([1, 0, 0, 0, 0, 1, 0x1B, 0x16, 0, 0xA1])
    mc = SimpleNamespace(name="AA:BB:CC:DD:EE:FF", service_uuids=ffe0, manufacturer_data={46838: raw})
    assert _is_mc3000(mc)
    assert _is_mc3000(SimpleNamespace(name="Charger", service_uuids=ffe0, manufacturer_data={}))
    # same name without the service, or the service alone, is something else
    assert not _is_mc3000(SimpleNamespace(name="Charger", service_uuids=[], manufacturer_data={}))
    assert not _is_mc3000(SimpleNamespace(name="SimpleBLEPeripheral", service_uuids=["0000fff0-0000-1000-8000-00805f9b34fb"], manufacturer_data={}))
    assert not _is_mc3000(SimpleNamespace(name="HMSoft", service_uuids=ffe0, manufacturer_data={}))


async def test_error_banner_synced_with_bell_and_push(hass, setup):
    from homeassistant.components import persistent_notification as pn

    mgr = setup.runtime_data
    calls = []
    hass.services.async_register("notify", "mobile_app_phone", lambda call: calls.append(call.data))
    mgr.data["settings"]["notify_targets"] = ["notify.mobile_app_phone"]
    bid = mgr._banner("error", "Schacht 1 (AA01): Akku entfernt.")
    await hass.async_block_till_done()
    nid = f"skyrc_mc3000_{setup.entry_id}_error_{bid}"
    assert nid in pn._async_get_or_create_notifications(hass)
    # confirm in the card: bell entry and push go away
    mgr.dismiss_banner(bid)
    await hass.async_block_till_done()
    assert nid not in pn._async_get_or_create_notifications(hass)
    assert {"message": "clear_notification", "data": {"tag": nid}} in calls
    # dismiss at the bell: the banner goes away
    bid = mgr._banner("error", "Schacht 2: Zeitlimit.")
    await hass.async_block_till_done()
    pn.async_dismiss(hass, f"skyrc_mc3000_{setup.entry_id}_error_{bid}")
    await hass.async_block_till_done()
    assert all(b["id"] != bid for b in mgr.data["errors"])
    # Android: a swiped push confirms the banner
    bid = mgr._banner("error", "Schacht 3: zu heiß.")
    hass.bus.async_fire("mobile_app_notification_cleared", {"tag": f"skyrc_mc3000_{setup.entry_id}_error_{bid}"})
    await hass.async_block_till_done()
    assert all(b["id"] != bid for b in mgr.data["errors"])


async def test_error_sync_survives_restart(hass, setup):
    from homeassistant.components import persistent_notification as pn

    mgr = setup.runtime_data
    bid = mgr._banner("error", "Schacht 1: Akku entfernt.")
    mgr._link_offer([{"action": "MC3000_OFF_x_1", "title": "Ladegerät ausschalten"}], bid)
    assert mgr.data["error_seq"] == bid
    nid = f"skyrc_mc3000_{setup.entry_id}_error_{bid}"
    # restart: HA forgets the bell silently, the integration subscribes again
    pn._async_get_or_create_notifications(hass).clear()
    for unsub in mgr._error_unsubs:
        unsub()
    mgr._error_unsubs.clear()
    mgr._start_error_sync()
    await hass.async_block_till_done()
    assert nid in pn._async_get_or_create_notifications(hass)
    assert any(b["id"] == bid for b in mgr.data["errors"])
    # the push button still confirms after the restart (stored with the banner)
    hass.bus.async_fire("mobile_app_notification_action", {"action": "MC3000_OFF_x_1"})
    await hass.async_block_till_done()
    assert all(b["id"] != bid for b in mgr.data["errors"])
    assert nid not in pn._async_get_or_create_notifications(hass)
    # numbers are not reused once all errors are confirmed
    assert mgr._banner("error", "Schacht 2: Zeitlimit.") > bid



async def test_done_banner_deleted_clears_push(hass, setup):
    """Deleting the done banner in card or panel removes the push; trimming does not."""
    mgr = setup.runtime_data
    calls = []
    hass.services.async_register("notify", "mobile_app_phone", lambda call: calls.append(call.data))
    mgr.data["settings"]["notify_targets"] = ["notify.mobile_app_phone"]
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    await _charge_done(hass, setup)
    await hass.async_block_till_done()
    done = [b for b in mgr.banners if b["kind"] == "done"][-1]
    tag = f"skyrc_mc3000_{setup.entry_id}_done_{done['id']}"
    push = [c for c in calls if c.get("data", {}).get("tag") == tag]
    assert push and push[0]["message"] != "clear_notification"
    seq = mgr.data["error_seq"]
    assert seq >= done["id"]  # numbers survive a restart
    mgr.dismiss_banner(done["id"])
    await hass.async_block_till_done()
    assert {"message": "clear_notification", "data": {"tag": tag}} in calls
    # banners that drop out of the list keep their push
    calls.clear()
    for i in range(12):
        mgr._banner("done", f"Schacht 1 ist fertig ({i}).")
    mgr.dismiss_banner(done["id"] + 1)  # already trimmed away
    await hass.async_block_till_done()
    assert not [c for c in calls if c["message"] == "clear_notification"]


async def test_delete_reminder_until_cause_returns(hass, setup):
    import time as _t
    mgr = setup.runtime_data
    # no reminder for charges without ID any more (decision 18.12.2026)
    assert not any(x["kind"] == "unlabeled" for x in mgr.reminders())
    # storage check: the interval restarts today
    mgr.save_cell("AA01", {})
    code, cell = "AA01", mgr.data["cells"]["AA01"]
    cell["last_charge_ts"] = cell["created"] = _t.time() - 400 * 86400
    # capacity test due: the deadline restarts as if tested, measurements stay untouched
    assert any(x["key"] == f"test:{code}" for x in mgr.reminders())
    mgr.care.done(f"test:{code}")
    assert not any(x["key"] == f"test:{code}" for x in mgr.reminders())
    assert mgr.next_due(cell)["test_ts"] > _t.time() and cell.get("tests", []) == []
    # storage check (only where an interval is set): restarts today
    for chem in mgr.data["settings"]["care_intervals"].values():
        chem["idle"] = chem.get("idle") or 180
    assert any(x["key"] == f"idle:{code}" for x in mgr.reminders())
    mgr.care.done(f"idle:{code}")
    assert not any(x["key"] == f"idle:{code}" for x in mgr.reminders())
    assert mgr.next_due(cell)["charge_ts"] > _t.time()
    try:
        mgr.care.done("idle:GIBTSNICHT")
    except ValueError:
        pass
    else:
        raise AssertionError("unknown reminder accepted")



async def test_unlabeled_statistics(hass, setup):
    """Finished runs without battery ID are counted per program; reset starts again."""
    mgr = setup.runtime_data
    assert mgr.unlabeled_view()["total"] == 0
    mgr.data["unlabeled_stats"]["counts"].update({"fast": 2, "charge": 3})
    view = mgr.unlabeled_view()
    assert [x["action"] for x in view["rows"]] == ["charge", "fast"]  # program order
    assert view["rows"][0]["label"] == "Schonend laden" and view["total"] == 5
    mgr.unlabeled_reset()
    assert mgr.unlabeled_view()["total"] == 0
    # a real finished run without ID counts, with an ID it does not
    await _poll(hass, setup)
    fake = FakeClient.instances[-1]
    res = await mgr.start([{"slot": 0, "model": "AA"}], "charge")
    assert res[0]["ok"], res
    await _poll(hass, setup)
    fake.slots[0].capacity_mah = 1800
    fake.slots[0].status = p.STATUS_DONE
    await _poll(hass, setup)
    assert mgr.unlabeled_view()["rows"] == [{"action": "charge", "label": "Schonend laden", "count": 1}]



async def test_deleted_weak_notice_returns_after_rating_change(hass, setup, monkeypatch):
    mgr = setup.runtime_data
    mgr.save_cell("AA01", {})
    state = {"weak": True, "level": "check"}
    monkeypatch.setattr(mgr, "_is_weak", lambda code, c: state["weak"])
    real_view = mgr.cell_view
    monkeypatch.setattr(mgr, "cell_view", lambda code, c, overview=False: {**real_view(code, c, overview=overview), "level": state["level"]})
    weak = lambda: any(x["key"] == "weak:AA01" for x in mgr.reminders())  # noqa: E731
    assert weak()
    mgr.care.done("weak:AA01")
    assert not weak()  # same rating: stays deleted
    state["level"] = "retire"
    assert weak()  # rating changed: back
    mgr.care.done("weak:AA01")
    state.update(weak=False)
    assert not weak()  # recovered: the deletion is forgotten
    state.update(weak=True, level="retire")
    assert weak()  # weak again later: back, even with the same rating as before



def test_damaged_statistics_start_again():
    from custom_components.skyrc_mc3000.manager import _stats
    assert _stats({"since": "gestern", "counts": {"charge": 2, "x": "viel"}})["counts"] == {"charge": 2}
    assert isinstance(_stats({"since": "gestern", "counts": {}})["since"], int)
    assert _stats("kaputt")["counts"] == {}


async def test_done_banner_synced_with_bell(hass, setup):
    """Done messages sent to the bell are deleted in both directions (19.12.2026)."""
    from homeassistant.components import persistent_notification as pn
    from homeassistant.setup import async_setup_component
    await async_setup_component(hass, "notify", {})
    mgr = setup.runtime_data
    mgr.data["settings"]["notify_targets"] = ["notify.persistent_notification"]
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    await _charge_done(hass, setup)
    await hass.async_block_till_done()
    done = [b for b in mgr.banners if b["kind"] == "done"][-1]
    tag = f"skyrc_mc3000_{setup.entry_id}_done_{done['id']}"
    assert tag in pn._async_get_or_create_notifications(hass)
    phone = []
    hass.services.async_register("notify", "mobile_app_phone", lambda call: phone.append(call.data))
    mgr.data["settings"]["notify_targets"].append("notify.mobile_app_phone")
    mgr.dismiss_banner(done["id"])  # card or panel
    await hass.async_block_till_done()
    assert tag not in pn._async_get_or_create_notifications(hass)
    assert phone == [{"message": "clear_notification", "data": {"tag": tag}}]  # exactly once
    # errors keep their full entry at the bell
    eid = mgr._banner("error", "Schacht 1 (AA01): Überhitzt.")
    mgr._send("Schacht 1: Überhitzt", "AA01", mgr.data["settings"]["notify_targets"], tag=mgr._error_tag(eid))
    await hass.async_block_till_done()
    entry = pn._async_get_or_create_notifications(hass)[mgr._error_tag(eid)]
    assert entry["title"] == "SkyRC MC3000: Fehler" and "Überhitzt." in entry["message"]
    # the other way: delete at the bell, the banner goes
    bid = mgr._banner("done", "Schacht 1 (AA01) ist fertig.")
    mgr._send("Akku fertig", "x", mgr.data["settings"]["notify_targets"], tag=mgr._done_tag(bid))
    await hass.async_block_till_done()
    pn.async_dismiss(hass, mgr._done_tag(bid))
    await hass.async_block_till_done()
    assert not any(b["id"] == bid for b in mgr.banners)
    # Android reports a swiped push
    bid = mgr._banner("done", "Schacht 1 (AA01) ist fertig.")
    hass.bus.async_fire("mobile_app_notification_cleared", {"tag": mgr._done_tag(bid)})
    await hass.async_block_till_done()
    assert not any(b["id"] == bid for b in mgr.banners)


async def test_backup_note_leaves_bell_with_list(hass, setup):
    from homeassistant.components import persistent_notification as pn
    mgr = setup.runtime_data
    nid = "skyrc_mc3000_override_backup"
    pn.async_create(hass, "x", notification_id=nid)
    mgr.data["override_backup"] = {"ts": 1, "cells": {}}
    mgr.override_backup_clear()
    await hass.async_block_till_done()
    assert nid not in pn._async_get_or_create_notifications(hass)
