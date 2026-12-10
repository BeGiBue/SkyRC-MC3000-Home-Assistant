"""Regression tests for the findings of the independent review (0.3.3)."""

import asyncio

import pytest

from custom_components.skyrc_mc3000 import protocol as p
from custom_components.skyrc_mc3000 import rules as r
from custom_components.skyrc_mc3000.client import ChargerNotConnected
from custom_components.skyrc_mc3000.const import DOMAIN

from .fake_charger import FakeClient
from .test_integration import _custom, _poll, setup  # noqa: F401 (fixtures)


# ------------------------------------------------------------ rules (unit)


def test_override_cannot_exceed_type_max():
    m = r.MODELS["18"]  # max 1500 mA
    with pytest.raises(ValueError, match="Maximum"):
        r.compute_params(m, 3000, "charge", overrides={"charge_ma": 3000})


def test_rule_ranges():
    assert r.check_rule("temp_cut_c", "45") == 45
    for k, v in (("temp_cut_c", 300), ("capacity_cut_factor", 3.5), ("time_limit_factor", 20),
                 ("ni_delta_v_mv", 300), ("li_turbo_c", 0), ("test_rest_min", "x")):
        with pytest.raises(ValueError):
            r.check_rule(k, v)


def test_long_charge_keeps_timer():
    big = r.compute_params(r.MODELS["21"], 5000, "charge", overrides={"charge_ma": 200})
    assert big.time_limit_min == 1440  # capped, not off
    t = r.compute_params(r.MODELS["21"], 5000, "test", overrides={"discharge_ma": 300})
    assert t.time_limit_min == 0  # a test must not be cut short


def test_li_stop_current_follows_override():
    t = r.compute_params(r.MODELS["18"], 3000, "charge", overrides={"charge_ma": 100})
    assert t.charge_term_ma < t.charge_ma


def test_no_lifepo4():
    assert "lifepo4" not in r.CHEM_BY_NAME
    with pytest.raises(ValueError):
        r.validate_types([{"key": "LFP", "label": "x", "chem": "lifepo4", "mah": 1500}])


# ------------------------------------------------------------ manager


async def test_config_and_cell_bounds(hass, setup, hass_ws_client):
    mgr = setup.runtime_data
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/config_save", "rules": {"temp_cut_c": 300}})
    assert not (await ws.receive_json())["success"]
    await ws.send_json({"id": 2, "type": f"{DOMAIN}/config_save", "settings": {"li_idle_days": "x"}})
    assert not (await ws.receive_json())["success"]
    await ws.send_json({"id": 3, "type": f"{DOMAIN}/config_save", "settings": {"notify_targets": "abc"}})
    assert not (await ws.receive_json())["success"]
    assert mgr.data["rules"]["temp_cut_c"] == 45 and mgr.data["settings"]["li_idle_days"] == 180
    with pytest.raises(ValueError, match="passt nicht"):
        mgr.save_cell("AA01", {"capacity_mah": 20000})
    assert "AA01" not in mgr.data["cells"]


async def test_start_command_fails_no_phantom(hass, setup):
    mgr = setup.runtime_data
    fake = FakeClient.instances[-1]
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})

    async def boom(mask):
        raise ChargerNotConnected("gone")

    fake.start = boom
    res = await mgr.start([{"slot": 0, "cell": "AA01"}], "charge")
    assert not res[0]["ok"]
    assert mgr.data["sessions"] == {}
    mgr.delete_cells(["AA01"])  # not stuck as "running"


async def test_leftover_done_is_not_a_start(hass, setup):
    mgr = setup.runtime_data
    fake = FakeClient.instances[-1]
    mgr.save_cell("21-01", {})
    st = fake.slots[1]
    st.status, st.capacity_mah, st.time_s = p.STATUS_DONE, 4321, 9000
    await _poll(hass, setup)

    async def lost(mask):  # START never arrives
        fake.started.append(mask)

    fake.start = lost
    res = await mgr.start([{"slot": 1, "cell": "21-01"}], "test")
    assert not res[0]["ok"]
    await _poll(hass, setup)
    cell = mgr.data["cells"]["21-01"]
    assert not cell.get("tests") and not cell.get("cycles")


async def test_old_error_does_not_end_new_session(hass, setup):
    mgr = setup.runtime_data
    fake = FakeClient.instances[-1]
    mgr.save_cell("AA01", {})
    fake.slots[0].status = 134  # error left from the previous run
    await _poll(hass, setup)
    orig = fake.start

    async def start(mask):
        await mgr.poll_once()  # poll between profile write and START
        await orig(mask)

    fake.start = start
    res = await mgr.start([{"slot": 0, "cell": "AA01"}], "charge")
    assert res[0]["ok"], res
    assert 0 in mgr.data["sessions"]
    assert not mgr.data["cells"]["AA01"].get("history")


async def test_concurrent_starts_are_serialized(hass, setup):
    mgr = setup.runtime_data
    fake = FakeClient.instances[-1]
    mgr.save_cell("AA01", {})
    fake.slots[2].voltage_mv, fake.slots[2].chem = 1280, 6
    await _poll(hass, setup)
    r1, r2 = await asyncio.gather(
        mgr.start([{"slot": 0, "cell": "AA01"}], "charge"),
        mgr.start([{"slot": 2, "cell": "AA01"}], "charge"),
    )
    assert [r1[0]["ok"], r2[0]["ok"]].count(True) == 1
    assert [s["cell"] for s in mgr.data["sessions"].values()] == ["AA01"]


async def test_failed_stop_is_reported_and_retried(hass, setup):
    mgr = setup.runtime_data
    fake = FakeClient.instances[-1]
    mgr.save_cell("AA01", {})
    fake.ignore_write.add(0)
    fake.stored[0] = (3, 0, 950)  # charger runs its own program
    await _poll(hass, setup)
    orig_stop = fake.stop

    async def broken(mask):
        raise ChargerNotConnected("gone")

    fake.stop = broken
    res = await mgr.start([{"slot": 0, "cell": "AA01"}], "charge")
    assert not res[0]["ok"] and "am Lader stoppen" in res[0]["reason"]
    assert mgr.data["sessions"][0]["stop_pending"]
    fake.stop = orig_stop
    await _poll(hass, setup)
    assert mgr.data["sessions"] == {} and fake.slots[0].status == p.STATUS_STANDBY


async def test_session_that_never_started_is_dropped(hass, setup):
    from unittest.mock import patch

    mgr = setup.runtime_data
    mgr.save_cell("AA01", {})
    mgr.data["sessions"][0] = {"cell": "AA01", "model": "AA", "action": "charge", "started": 1000.0}
    with patch("custom_components.skyrc_mc3000.manager._now", return_value=1000.0 + 300):
        await _poll(hass, setup)
    assert mgr.data["sessions"] == {}


async def test_update_disables_measurement_sensors_once(hass):
    """Installs from before 0.4.0 have the sensors enabled: switch them off once."""
    from unittest.mock import patch

    from homeassistant.helpers import entity_registry as er
    from homeassistant.setup import async_setup_component
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    from .test_integration import _fake_register

    await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, title="MC3000", data={"address": "AA:BB:CC:DD:EE:FF"}, unique_id="AA:BB:CC:DD:EE:FF")
    entry.add_to_hass(hass)
    reg = er.async_get(hass)
    old = reg.async_get_or_create("sensor", DOMAIN, "AA:BB:CC:DD:EE:FF_slot1_voltage", config_entry=entry)
    keep = reg.async_get_or_create("sensor", DOMAIN, "AA:BB:CC:DD:EE:FF_slot1_status", config_entry=entry)
    assert old.disabled_by is None
    with patch("custom_components.skyrc_mc3000.MC3000Client", FakeClient), \
         patch("homeassistant.components.bluetooth.async_setup", return_value=True), \
         patch("homeassistant.components.bluetooth.async_register_callback", side_effect=_fake_register), \
         patch("homeassistant.components.bluetooth_adapters.async_setup", return_value=True, create=True):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert reg.async_get(old.entity_id).disabled_by is er.RegistryEntryDisabler.INTEGRATION
        assert reg.async_get(keep.entity_id).disabled_by is None
        mgr = entry.runtime_data
        assert "measurement_sensors_off" in mgr.data["flags"]
        # the user turns it back on: a later start must not switch it off again
        reg.async_update_entity(old.entity_id, disabled_by=None)
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        assert reg.async_get(old.entity_id).disabled_by is None
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
