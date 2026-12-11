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


async def test_settings_validated(hass, setup):
    mgr = setup.runtime_data
    with pytest.raises(ValueError):
        mgr.save_config(None, {"plug_switch": "light.x"})
    with pytest.raises(ValueError):
        mgr.save_config(None, {"notify_url": "lovelace"})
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
    assert "25 Wh" in msg["message"] and "in 2 min ab" in msg["message"]
    assert msg["data"]["url"] == "/akkus" and msg["data"]["clickAction"] == "/akkus"
    assert mgr.plug.off_at
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=3))
    await hass.async_block_till_done()
    assert calls == ["turn_off"]
    assert mgr.state()["plug"]["on"] is False
    with pytest.raises(HomeAssistantError, match="ausgeschaltet"):
        await mgr.start([{"slot": 0, "cell": "AA01"}], "charge")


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
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=10))
    await hass.async_block_till_done()
    assert calls == []


async def test_error_offers_switch_off(hass, setup):
    mgr = setup.runtime_data
    fake = FakeClient.instances[-1]
    notify = async_mock_service(hass, "notify", "mobile_app_test")
    calls = await _plug(hass, mgr, plug_auto_off=True, notify_targets=["mobile_app_test"])
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    assert (await mgr.start([{"slot": 0, "cell": "AA01"}], "charge"))[0]["ok"]
    await _poll(hass, setup)
    fake.slots[0].status = 0x84  # an error code
    await _poll(hass, setup)
    data = notify[-1].data["data"]
    assert data["actions"][0]["action"] == mgr.plug.action_id
    assert mgr.plug.off_at is None  # never automatically after an error
    hass.bus.async_fire("mobile_app_notification_action", {"action": mgr.plug.action_id})
    await hass.async_block_till_done()
    assert calls == ["turn_off"]


async def test_last_run_after_error_offers_switch_off(hass, setup):
    mgr = setup.runtime_data
    fake = FakeClient.instances[-1]
    notify = async_mock_service(hass, "notify", "mobile_app_test")
    calls = await _plug(hass, mgr, plug_auto_off=True, notify_targets=["mobile_app_test"])
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    mgr.save_cell("1801", {})
    assert (await mgr.start([{"slot": 1, "cell": "1801"}], "charge"))[0]["ok"]
    assert (await mgr.start([{"slot": 0, "cell": "AA01"}], "charge"))[0]["ok"]
    await _poll(hass, setup)
    fake.slots[0].status = 0x84
    await _poll(hass, setup)
    fake.slots[1].status = p.STATUS_DONE
    await _poll(hass, setup)
    last = notify[-1].data
    assert "bleibt das Ladegerät an" in last["message"]
    assert last["data"]["actions"][0]["action"] == mgr.plug.action_id
    assert mgr.plug.off_at is None and calls == []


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
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=1))
    await hass.async_block_till_done()
    assert calls == [] and mgr.plug.off_at is None

    # last slot done, but saving fails: the charger stays on
    async def broken():
        raise OSError("disk full")

    real = mgr.flush
    mgr.flush = broken
    fake.slots[1].status = p.STATUS_DONE
    await _poll(hass, setup)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=2))
    await hass.async_block_till_done()
    assert calls == []

    # saved: now it switches off
    mgr.flush = real
    saved = []

    async def flush():
        saved.append(True)
        await real()

    mgr.flush = flush
    assert mgr.plug.run_ended("done")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=3))
    await hass.async_block_till_done()
    assert saved and calls == ["turn_off"]
    li = next(c for c in mgr.data["cells"].values() if c["model"] == "18")
    assert li["history"][-1]["result"] == "done"
