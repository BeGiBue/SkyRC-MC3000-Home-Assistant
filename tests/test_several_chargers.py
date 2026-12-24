"""Several chargers at once: one battery list, everything else separate (#9)."""
from contextlib import contextmanager
from copy import deepcopy
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.exceptions import HomeAssistantError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.skyrc_mc3000 import get_manager, protocol as p, storage
from custom_components.skyrc_mc3000.const import DOMAIN
from custom_components.skyrc_mc3000.shared import HUB, hub_of

from .fake_charger import FakeClient
from .test_integration import _custom, _fake_register, _poll, setup  # noqa: F401 (fixtures)
from .test_storage import SHARED, _cell, _old, _put

SECOND = "AA:BB:CC:DD:EE:02"


@contextmanager
def _patched():
    with patch("custom_components.skyrc_mc3000.MC3000Client", FakeClient), \
         patch("homeassistant.components.bluetooth.async_register_callback", side_effect=_fake_register):
        yield


@pytest.fixture
async def two(hass, setup):  # noqa: F811
    entry = MockConfigEntry(domain=DOMAIN, title="Keller", data={"address": SECOND}, unique_id=SECOND)
    entry.add_to_hass(hass)
    with _patched():
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        from custom_components.skyrc_mc3000 import i18n
        entry.runtime_data.t = i18n.GERMAN
        await _poll(hass, setup)
        await _poll(hass, entry)
        yield setup, entry
        if hass.config_entries.async_get_entry(entry.entry_id):
            await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_common_list_and_separate_devices(hass, two, hass_storage):
    a, b = (e.runtime_data for e in two)
    a.save_cell("AA01", {"note": "eins"})
    b.save_cell("AA02", {})
    assert set(a.data["cells"]) == set(b.data["cells"]) == {"AA01", "AA02"}
    b.save_config({"temp_cut_c": 41}, {"notify_targets": ["x"], "plug_switch": "switch.keller"})
    assert a.data["rules"]["temp_cut_c"] == 41 and a.data["settings"]["notify_targets"] == ["x"]
    assert a.data["settings"]["plug_switch"] == ""
    a._banner("error", "Schacht 1: Fehler")
    assert not b.data["errors"]
    await a.flush()
    file = hass_storage[SHARED]["data"]
    assert set(file["devices"]) == {e.entry_id for e in two}
    assert file["devices"][two[1].entry_id]["settings"]["plug_switch"] == "switch.keller"
    assert len(file["devices"][two[0].entry_id]["errors"]) == 1
    assert "plug_switch" not in file["settings"] and set(file["cells"]) == {"AA01", "AA02"}
    # a type is there for both, and still in use is still in use
    with pytest.raises(ValueError):
        b.save_types([t for t in b.data["types"] if t["key"] != "AA"])


async def test_same_battery_never_in_two_chargers(hass, two):
    a, b = (e.runtime_data for e in two)
    a.save_cell("AA01", {})
    request = [{"slot": 0, "cell": "AA01"}]
    assert (await a.start(request, "charge"))[0]["ok"]
    plan = b.plan(request, "charge")[0]
    assert not plan.ok and plan.reason == "AA01 läuft schon in MC3000, Schacht 1"
    assert not (await b.start(request, "charge"))[0]["ok"] and not b.data["sessions"]
    with pytest.raises(ValueError):
        b.delete_cells(["AA01"])
    assert b.busy_cells() == {"AA01": 0} and not b.active_cells()
    # runs of batteries without a number do not block each other
    assert b.plan([{"slot": 0, "model": "AA"}], "charge")[0].ok
    await a.stop(0)
    assert (await b.start(request, "charge"))[0]["ok"]
    assert hub_of(hass).starting == {}


async def test_battery_stays_blocked_while_its_charger_is_away(hass, two):
    """It goes on charging by itself, disabled or restarting."""
    a, b = (e.runtime_data for e in two)
    a.save_cell("AA01", {})
    request = [{"slot": 0, "cell": "AA01"}]
    assert (await a.start(request, "charge"))[0]["ok"]
    await hass.config_entries.async_set_disabled_by(two[0].entry_id, ConfigEntryDisabler.USER)
    plan = b.plan(request, "charge")[0]
    assert not plan.ok and plan.reason == "AA01 läuft schon in MC3000, Schacht 1"
    # its entry is deleted: free again
    assert await hass.config_entries.async_remove(two[0].entry_id)
    assert b.plan(request, "charge")[0].ok and "AA01" in b.data["cells"]


@pytest.mark.parametrize("slow", [0, 1])
async def test_the_entry_added_first_counts(hass, setup, hass_storage, slow):  # noqa: F811
    """Both are set up at the same time, whichever is faster."""
    import asyncio
    from custom_components.skyrc_mc3000 import manager as module
    assert await hass.config_entries.async_unload(setup.entry_id)
    assert await hass.config_entries.async_remove(setup.entry_id)
    for key in [k for k in hass_storage if k.startswith(DOMAIN)]:
        hass_storage.pop(key)
    entries = []
    for number in (1, 2):
        entry = MockConfigEntry(domain=DOMAIN, title=f"Nr. {number}", data={"address": f"AA:BB:CC:DD:EE:0{number}"})
        entry.add_to_hass(hass)
        _put(hass_storage, f"{DOMAIN}.{entry.entry_id}", {**_old({"AA01": _cell(f"von {number}")}), "rules": {"temp_cut_c": 40 + number}})
        entries.append(entry)
    waits = iter([0.05, 0] if slow == 0 else [0, 0.05])
    original = hass.async_add_executor_job

    async def job(target, *args):
        if target is module.device.languages:
            await asyncio.sleep(next(waits))
        return await original(target, *args)

    with _patched(), patch.object(hass, "async_add_executor_job", side_effect=job):
        await asyncio.gather(*(hass.config_entries.async_setup(e.entry_id) for e in entries))
    first = entries[0].runtime_data
    assert first.data["cells"]["AA01"]["note"] == "von 1" and first.data["rules"]["temp_cut_c"] == 41
    assert first.data["settings"]["plug_switch"] == "switch.lader"
    assert entries[1].runtime_data._aside == 1
    for e in entries:
        assert await hass.config_entries.async_unload(e.entry_id)


async def test_two_starts_at_the_same_moment(hass, two):
    import asyncio
    a, b = (e.runtime_data for e in two)
    a.save_cell("AA01", {})
    request = [{"slot": 0, "cell": "AA01"}]
    gate, write = asyncio.Event(), a.client.write_profile

    async def slow(*args):
        await gate.wait()
        return await write(*args)

    a.client.write_profile = slow
    first = hass.async_create_task(a.start(request, "charge"))
    await asyncio.sleep(0)
    assert not (await b.start(request, "charge"))[0]["ok"]
    gate.set()
    assert (await first)[0]["ok"] and not b.data["sessions"]
    # a failed start gives the battery free again
    await a.stop(0)
    a.client.write_profile = AsyncMock(side_effect=RuntimeError)
    assert not (await a.start(request, "charge"))[0]["ok"]
    assert b.plan(request, "charge")[0].ok


async def test_messages_carry_the_name(hass, two):
    from homeassistant.components import persistent_notification as pn
    phone = async_mock_service(hass, "notify", "mobile_app_x")
    a, b = (e.runtime_data for e in two)
    a.save_config(None, {"notify_targets": ["mobile_app_x"], "reminder_targets": ["mobile_app_x"]})
    b.send_plain("Akku fertig", "Schacht 1 (AA01) ist fertig.")
    b._banner("error", "Schacht 2: Fehler")
    await hass.async_block_till_done()
    assert phone[-1].data["title"] == "Keller · Akku fertig"
    assert "Keller: Fehler" in [n["title"] for n in pn._async_get_or_create_notifications(hass).values()]
    a._send("Akkupflege", "AA01", ["mobile_app_x"], urgent=False)
    await hass.async_block_till_done()
    assert phone[-1].data["title"] == "Akkupflege"  # concerns no single charger


async def test_reminders_exist_once(hass, two):
    a, b = (e.runtime_data for e in two)
    assert a.care is b.care and a.care.cancel and not b._care.cancel
    a.save_cell("AA01", {})
    a.data["cells"]["AA01"]["created"] = 1
    assert [x["key"] for x in b.reminders()] == ["test:AA01"]
    assert (await b.start([{"slot": 0, "cell": "AA01"}], "charge"))[0]["ok"]
    assert not a.reminders()  # in use, at whichever charger
    # the first charger is removed: the second looks after the reminders
    assert await hass.config_entries.async_unload(two[0].entry_id)
    assert b.care is b._care and b.care.cancel


async def test_plugs_stay_separate(hass, two):
    a, b = (e.runtime_data for e in two)
    a.save_config(None, {"plug_switch": "switch.eins"})
    with pytest.raises(ValueError, match="gehört schon zu „MC3000“"):
        b.save_config(None, {"plug_switch": "switch.eins"})
    a.save_config(None, {"plug_switch": "switch.eins"})  # its own one again
    b.save_config(None, {"plug_switch": "switch.zwei"})
    hass.states.async_set("switch.eins", "on")
    hass.states.async_set("switch.zwei", "on")
    calls = []

    async def off(call):
        ids = call.data["entity_id"]
        for entity in [ids] if isinstance(ids, str) else ids:
            calls.append(entity)
            hass.states.async_set(entity, "off")

    hass.services.async_register("switch", "turn_off", off)
    a.data["cells"]["AA01"] = _cell()
    assert (await b.start([{"slot": 0, "cell": "AA01"}], "charge"))[0]["ok"]
    await a.plug.emergency("cut", "switch.eins", a.plug.emergency_revision)
    await hass.async_block_till_done()
    assert set(calls) == {"switch.eins"}
    assert a.plug.locked and not b.plug.locked and 0 in b.data["sessions"]


async def test_right_charger_or_none(hass, two):
    first, second = two
    assert get_manager(hass) is first.runtime_data
    assert get_manager(hass, second.entry_id) is second.runtime_data
    for name, data in (("start", {"slots": [1], "action": "charge", "model": "AA"}), ("stop", {"slots": [1]})):
        with pytest.raises(HomeAssistantError, match="Mehrere Ladegeräte"):
            await hass.services.async_call(DOMAIN, name, data, blocking=True)
    await hass.services.async_call(DOMAIN, "start", {"slots": [1], "action": "charge", "model": "AA", "entry_id": second.entry_id}, blocking=True)
    assert second.runtime_data.data["sessions"] and not first.runtime_data.data["sessions"]
    assert await hass.config_entries.async_unload(first.entry_id)
    with pytest.raises(HomeAssistantError, match="nicht bereit"):
        get_manager(hass)  # never the other one instead
    await hass.services.async_call(DOMAIN, "stop", {"slots": [1], "entry_id": second.entry_id}, blocking=True)


async def test_one_charger_leaves_and_returns(hass, two, hass_storage):
    a, b = (e.runtime_data for e in two)
    a._banner("error", "Schacht 1: Fehler")
    a.save_cell("AA01", {})
    assert await hass.config_entries.async_unload(two[0].entry_id)
    b.save_cell("AA02", {})
    await b.flush()
    assert len(hass_storage[SHARED]["data"]["devices"][two[0].entry_id]["errors"]) == 1
    assert [c["loaded"] for c in b.state()["chargers"]] == [False, True]
    b.hub.devices[two[0].entry_id]["sessions"]["1"] = {"model": "AA", "action": "charge"}
    assert b.state()["chargers"][0]["running"] == 1  # it goes on by itself
    assert await hass.config_entries.async_setup(two[0].entry_id)
    a = two[0].runtime_data
    assert set(a.data["cells"]) == {"AA01", "AA02"} and a.data["cells"] is b.data["cells"]
    assert len(a.data["errors"]) == 1
    # removed for good: batteries stay, its own part goes
    assert await hass.config_entries.async_remove(two[0].entry_id)
    await b.flush()
    assert set(hass_storage[SHARED]["data"]["devices"]) == {two[1].entry_id}
    assert set(b.data["cells"]) == {"AA01", "AA02"} and b.state()["chargers"] == []


async def test_old_second_entry_joins_while_the_first_runs(hass, setup, hass_storage):  # noqa: F811
    from custom_components.skyrc_mc3000.archive import CurveArchive
    a = setup.runtime_data
    a.save_cell("AA01", {"note": "erster"})
    assert (await a.start([{"slot": 0, "cell": "AA01"}], "charge"))[0]["ok"]
    session = a.data["sessions"][0]
    entry = MockConfigEntry(domain=DOMAIN, title="Keller", data={"address": SECOND}, unique_id=SECOND)
    entry.add_to_hass(hass)
    token = "b" * 32
    old = _old({"AA01": _cell("zweiter"), "AA05": _cell("neu")}, {"AA05": token})
    _put(hass_storage, f"{DOMAIN}.{entry.entry_id}", old)
    _put(hass_storage, f"{DOMAIN}.{entry.entry_id}.archive/{token}", {"tests": [{"ts": 9, "log": []}]})
    before = deepcopy(hass_storage[f"{DOMAIN}.{entry.entry_id}"])
    write = CurveArchive.write

    async def busy(self, *args):  # the first charger goes on working meanwhile
        a.data["cells"]["AA01"]["note"] = "geändert"
        a.save_cell("AA07", {})
        await write(self, *args)

    with _patched(), patch.object(CurveArchive, "write", busy):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    b = entry.runtime_data
    assert a.data["cells"] is b.data["cells"] and set(a.data["cells"]) == {"AA01", "AA05", "AA07"}
    assert a.data["cells"]["AA01"]["note"] == "geändert"
    assert a.data["damaged"]["cells"]["AA01"]["note"] == "zweiter"
    assert a.data["sessions"][0] is session
    assert b.data["errors"] and not a.data["errors"]
    assert b.data["settings"]["plug_switch"] == "switch.lader" and a.data["settings"]["plug_switch"] == ""
    assert (await b.export_curves())["AA05"] == {"tests": [{"ts": 9, "log": []}]}
    assert hass_storage[f"{DOMAIN}.{entry.entry_id}"] == before
    await b.flush()
    assert set(hass_storage[SHARED]["data"]["moved"]) >= {entry.entry_id}
    for e in (setup, entry):
        assert await hass.config_entries.async_unload(e.entry_id)
    hass.data.pop(HUB, None)
    with _patched():
        for e in (entry, setup):  # the other order after a restart
            assert await hass.config_entries.async_setup(e.entry_id)
    assert set(setup.runtime_data.data["cells"]) == {"AA01", "AA05", "AA07"}
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_second_waits_if_the_first_uses_its_old_file(hass, setup, hass_storage):  # noqa: F811
    assert await hass.config_entries.async_unload(setup.entry_id)
    for key in [k for k in hass_storage if k.startswith(SHARED)]:
        hass_storage.pop(key)
    _put(hass_storage, f"{DOMAIN}.{setup.entry_id}", _old({"AA01": _cell()}))
    entry = MockConfigEntry(domain=DOMAIN, title="Keller", data={"address": SECOND}, unique_id=SECOND)
    entry.add_to_hass(hass)
    with _patched():
        with patch.object(storage, "move", side_effect=OSError):
            assert await hass.config_entries.async_setup(setup.entry_id)
        assert not setup.runtime_data.uses_shared_storage
        assert not await hass.config_entries.async_setup(entry.entry_id)
        assert entry.state is ConfigEntryState.SETUP_RETRY
        assert await hass.config_entries.async_reload(setup.entry_id)  # now the move works
        assert await hass.config_entries.async_reload(entry.entry_id)
    assert set(entry.runtime_data.data["cells"]) == {"AA01"}
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_same_plug_in_two_old_files(hass, two):
    a, b = (e.runtime_data for e in two)
    a.save_config(None, {"plug_switch": "switch.eins"})
    assert await hass.config_entries.async_unload(two[1].entry_id)
    hub_of(hass).devices[two[1].entry_id]["settings"].update(plug_switch="switch.eins", plug_auto_off=True)
    assert await hass.config_entries.async_setup(two[1].entry_id)
    settings = two[1].runtime_data.data["settings"]
    assert settings["plug_switch"] == "" and settings["plug_auto_off"] is False
    assert a.data["settings"]["plug_switch"] == "switch.eins"


async def test_names_and_overview(hass, two):
    a, b = (e.runtime_data for e in two)
    await a.start([{"slot": 0, "model": "AA"}], "charge")
    rows = b.state()["chargers"]
    assert [(x["name"], x["running"], x["loaded"]) for x in rows] == [("MC3000", 1, True), ("Keller", 0, True)]
    assert b.state()["name"] == "Keller" and b.state()["entry_id"] == two[1].entry_id
    hass.config_entries.async_update_entry(two[1], title="MC3000")
    assert [x["name"] for x in b.state()["chargers"]] == ["MC3000 (EE:FF)", "MC3000 (EE:02)"]


async def test_cards_hear_of_the_other_charger(hass, two, hass_ws_client):
    a, b = (e.runtime_data for e in two)
    seen = []
    b.add_listener(lambda: seen.append(set(b.data["cells"])))
    a.save_cell("AA01", {})
    await hass.async_block_till_done()
    assert seen[-1] == {"AA01"}
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/subscribe", "entry_id": two[1].entry_id})
    assert (await ws.receive_json())["success"]
    assert (await ws.receive_json())["event"]["name"] == "Keller"
    await ws.send_json({"id": 2, "type": f"{DOMAIN}/config_get", "entry_id": two[1].entry_id})
    while (msg := await ws.receive_json())["id"] != 2:
        pass
    assert msg["success"] and "plug_switch" in msg["result"]["settings"]


async def test_one_charger_alone_shows_nothing_new(hass, setup):  # noqa: F811
    state = setup.runtime_data.state()
    assert state["chargers"] == [] and state["name"] is None
    phone = async_mock_service(hass, "notify", "mobile_app_x")
    setup.runtime_data._send("Akku fertig", "x", ["mobile_app_x"])
    await hass.async_block_till_done()
    assert phone[-1].data["title"] == "Akku fertig"


async def test_further_charger_gets_a_name(hass, setup):  # noqa: F811
    with _patched(), patch("homeassistant.components.bluetooth.async_request_active_scan", AsyncMock(), create=True), \
         patch("custom_components.skyrc_mc3000.config_flow.async_discovered_service_info", return_value=[]):
        flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        assert flow.get("step_id") == "manual", flow
        field = next(k for k in flow["data_schema"].schema if k == "name")
        assert field.default() == "SkyRC MC3000 2"
        done = await hass.config_entries.flow.async_configure(flow["flow_id"], {"address": SECOND, "name": " Keller "})
        await hass.async_block_till_done()
        assert done["title"] == "Keller"
        entry = done["result"]
        assert entry.state is ConfigEntryState.LOADED and entry.runtime_data.data["cells"] is setup.runtime_data.data["cells"]
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_run_ends_at_the_right_charger(hass, two):
    a, b = (e.runtime_data for e in two)
    a.save_cell("AA01", {})
    a.save_cell("AA02", {})
    assert (await a.start([{"slot": 0, "cell": "AA01"}], "charge"))[0]["ok"]
    assert (await b.start([{"slot": 0, "cell": "AA02"}], "charge"))[0]["ok"]
    b.client.slots[0].status, b.client.slots[0].capacity_mah = p.STATUS_DONE, 1500
    await _poll(hass, two[0])
    await _poll(hass, two[1])
    assert list(a.data["sessions"]) == [0] and not b.data["sessions"]
    assert a.data["cells"]["AA02"]["history"] and not a.data["cells"]["AA01"].get("history")
    assert b.banners and not a.banners


def _intact(hass_storage, *codes):
    data = hass_storage[SHARED]["data"]
    return set(codes) <= set(data.get("cells", {})) and "care_time" in data.get("settings", {})


@pytest.mark.parametrize("seed", range(6))
async def test_reloading_both_at_once_never_empties_the_file(hass, two, hass_storage, seed):
    """Slow disk: every read and write takes a moment."""
    import asyncio
    from random import Random
    from homeassistant.helpers.storage import Store
    rnd = Random(seed)
    two[0].runtime_data.save_cell("AA01", {"note": "da"})
    two[1].runtime_data.save_cell("AA02", {})
    load, save = Store.async_load, Store.async_save

    async def slow_load(self):
        await asyncio.sleep(rnd.random() / 200)
        return await load(self)

    async def slow_save(self, data):
        await asyncio.sleep(rnd.random() / 200)
        await save(self, data)

    with patch.object(Store, "async_load", slow_load), patch.object(Store, "async_save", slow_save):
        for _ in range(3):
            assert all(await asyncio.gather(*(hass.config_entries.async_reload(e.entry_id) for e in two)))
            assert _intact(hass_storage, "AA01", "AA02")
    a, b = (e.runtime_data for e in two)
    assert a.data["cells"] is b.data["cells"] and a.data["cells"]["AA01"]["note"] == "da"
    assert a.hub is b.hub is hub_of(hass) and len(a.hub.managers) == 2


async def test_late_write_after_the_last_unload(hass, setup, hass_storage):  # noqa: F811
    import asyncio
    mgr = setup.runtime_data
    mgr.save_cell("AA01", {})
    async with mgr.hub._write_lock:  # both have to wait
        late = hass.async_create_task(mgr.hub.save_now())
        stop = hass.async_create_task(hass.config_entries.async_unload(setup.entry_id))
        await asyncio.sleep(0)
    await stop
    await asyncio.gather(late, return_exceptions=True)
    await mgr.hub.save_now()  # still later
    mgr.hub.save()
    assert _intact(hass_storage, "AA01") and hub_of(hass) is not mgr.hub


async def test_setup_that_fails_after_loading(hass, setup, hass_storage, freezer):  # noqa: F811
    from datetime import timedelta
    from pytest_homeassistant_custom_component.common import async_fire_time_changed
    setup.runtime_data.save_cell("AA01", {})
    setup.runtime_data.data["flags"].clear()  # makes the next setup save something
    assert await hass.config_entries.async_unload(setup.entry_id)
    with patch.object(hass.config_entries, "async_forward_entry_setups", side_effect=RuntimeError):
        assert not await hass.config_entries.async_setup(setup.entry_id)
    freezer.tick(timedelta(seconds=5))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert _intact(hass_storage, "AA01")
    assert await hass.config_entries.async_reload(setup.entry_id)
    assert set(setup.runtime_data.data["cells"]) == {"AA01"}


async def test_first_one_ends_while_the_second_joins(hass, setup, hass_storage):  # noqa: F811
    from custom_components.skyrc_mc3000.archive import CurveArchive
    setup.runtime_data.save_cell("AA01", {})
    await setup.runtime_data.flush()
    entry = MockConfigEntry(domain=DOMAIN, title="Keller", data={"address": SECOND}, unique_id=SECOND)
    entry.add_to_hass(hass)
    token = "c" * 32
    _put(hass_storage, f"{DOMAIN}.{entry.entry_id}", _old({"AA05": _cell()}, {"AA05": token}))
    _put(hass_storage, f"{DOMAIN}.{entry.entry_id}.archive/{token}", {"tests": []})
    write = CurveArchive.write

    async def gone(self, *args):
        setup.runtime_data.detach()  # as after a failed setup, without the lock
        await write(self, *args)

    with _patched():
        with patch.object(CurveArchive, "write", gone):
            assert not await hass.config_entries.async_setup(entry.entry_id)
        assert entry.state is ConfigEntryState.SETUP_RETRY and _intact(hass_storage, "AA01")
        assert await hass.config_entries.async_reload(entry.entry_id)
    assert set(entry.runtime_data.data["cells"]) == {"AA01", "AA05"}
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_old_run_does_not_end_at_another_battery(hass, setup, hass_storage):  # noqa: F811
    setup.runtime_data.save_cell("AA01", {"note": "erster"})
    entry = MockConfigEntry(domain=DOMAIN, title="Keller", data={"address": SECOND}, unique_id=SECOND)
    entry.add_to_hass(hass)
    _put(hass_storage, f"{DOMAIN}.{entry.entry_id}", _old({"AA01": _cell("zweiter")}))
    with _patched(), patch("custom_components.skyrc_mc3000.manager.MC3000Manager.async_start"):
        assert await hass.config_entries.async_setup(entry.entry_id)
        b = entry.runtime_data
        assert b.data["sessions"][2]["cell"] is None and not b.active_cells()
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_emergency_stop_without_a_plug_can_be_unlocked(hass, two):
    a, b = (e.runtime_data for e in two)
    a.save_config(None, {"plug_switch": "switch.eins"})
    assert await hass.config_entries.async_unload(two[1].entry_id)
    # not even while the other one is away
    hub_of(hass).devices[two[1].entry_id]["settings"]["plug_switch"] = "switch.zwei"
    with pytest.raises(ValueError, match="Keller"):
        a.save_config(None, {"plug_switch": "switch.zwei"})
    hub_of(hass).devices[two[1].entry_id].update(plug={"emergency": True})
    hub_of(hass).devices[two[1].entry_id]["settings"]["plug_switch"] = "switch.eins"
    assert await hass.config_entries.async_setup(two[1].entry_id)
    b = two[1].runtime_data
    assert b.plug.locked and b.plug.switch == ""
    b.save_config(None, {"plug_switch": "switch.zwei"})
    with pytest.raises(ValueError, match="Not-Aus"):
        b.save_config(None, {"plug_switch": "switch.drei"})


async def test_version_1_ran_in_between(hass, two, hass_storage):
    """With several chargers the data of 2.0 stay, in every order."""
    a, _b = (e.runtime_data for e in two)
    a.save_cell("AA01", {"note": "2.0"})
    second = two[1].entry_id
    a.hub.moved[second] = "früher"
    assert await hass.config_entries.async_unload(second)
    _put(hass_storage, f"{DOMAIN}.{second}", _old({"AA01": _cell("1.9"), "AA09": _cell()}))
    assert await hass.config_entries.async_setup(second)
    assert set(a.data["cells"]) == {"AA01"} and a.data["cells"]["AA01"]["note"] == "2.0"
    assert a.hub.moved[second] == storage.fingerprint(hass_storage[f"{DOMAIN}.{second}"]["data"])


async def test_deleted_battery_leaves_no_forecast_behind(hass, two):
    a, b = (e.runtime_data for e in two)
    a.save_cell("AA01", {})
    b.predictor.groups["AA"] = ["alt"]
    a.delete_cells(["AA01"])
    assert "AA" not in b.predictor.groups


async def test_old_state_never_overwrites_a_new_one(hass, setup, hass_storage):  # noqa: F811
    old = setup.runtime_data
    old.save_cell("AA01", {})
    assert await hass.config_entries.async_reload(setup.entry_id)
    setup.runtime_data.save_cell("AA02", {})
    await setup.runtime_data.flush()
    await old.hub.save_now()
    assert _intact(hass_storage, "AA01", "AA02")


async def test_changes_the_disk_refused_are_written_later(hass, setup, hass_storage, freezer):  # noqa: F811
    from datetime import timedelta
    from homeassistant.helpers.storage import Store
    from pytest_homeassistant_custom_component.common import async_fire_time_changed
    mgr = setup.runtime_data
    await mgr.flush()
    mgr.save_cell("AA01", {})

    async def full(self, data):
        """The disk is full: Home Assistant only logs that."""

    with patch.object(Store, "async_save", full), pytest.raises(HomeAssistantError):
        await mgr.async_stop()
    assert "AA01" not in hass_storage[SHARED]["data"]["cells"]
    freezer.tick(timedelta(seconds=5))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert _intact(hass_storage, "AA01")


def _more(hass, number):
    entry = MockConfigEntry(domain=DOMAIN, title=f"Nr. {number}", data={"address": f"AA:BB:CC:DD:EE:0{number}"})
    entry.add_to_hass(hass)
    return entry


async def test_removed_while_the_last_one_ends_and_another_starts(hass, two, hass_storage):
    import asyncio
    two[0].runtime_data.save_cell("AA01", {})
    await two[0].runtime_data.flush()
    assert await hass.config_entries.async_unload(two[1].entry_id)
    third, fourth = _more(hass, 3), _more(hass, 4)
    _put(hass_storage, f"{DOMAIN}.{fourth.entry_id}", _old({"AA50": _cell()}, {}))
    tasks = []
    async with hub_of(hass).lock:  # all of them have to wait, in this order
        for job in (hass.config_entries.async_unload(two[0].entry_id), hass.config_entries.async_setup(third.entry_id),
                    hass.config_entries.async_remove(fourth.entry_id)):
            tasks.append(hass.async_create_task(job))
            for _ in range(100):
                await asyncio.sleep(0)
    await asyncio.gather(*tasks)
    third.runtime_data.save_cell("AA02", {})
    await third.runtime_data.flush()
    assert _intact(hass_storage, "AA01", "AA02", "AA50")
    assert await hass.config_entries.async_unload(third.entry_id)


async def test_same_plug_in_the_file_the_first_keeps_it(hass, two, hass_storage):
    two[0].runtime_data.save_config(None, {"plug_switch": "switch.eins"})
    await two[0].runtime_data.flush()
    for e in reversed(two):
        assert await hass.config_entries.async_unload(e.entry_id)
    hass_storage[SHARED]["data"]["devices"][two[1].entry_id]["settings"]["plug_switch"] = "switch.eins"
    for e in two:
        assert await hass.config_entries.async_setup(e.entry_id)
    assert [e.runtime_data.data["settings"]["plug_switch"] for e in two] == ["switch.eins", ""]


async def test_an_old_start_does_not_free_a_new_one(hass, two):
    import asyncio
    a, b = (e.runtime_data for e in two)
    a.save_cell("AA01", {})
    request = [{"slot": 0, "cell": "AA01"}]
    gates = [asyncio.Event(), asyncio.Event()]

    async def fails(*_args):
        await gates[0].wait()
        raise TimeoutError

    b.client.write_profile = fails
    old = hass.async_create_task(b.start(request, "charge"))
    await asyncio.sleep(0)
    assert await hass.config_entries.async_reload(two[1].entry_id)
    b = two[1].runtime_data
    await b.poll_once()
    write = b.client.write_profile

    async def slow(*args):
        await gates[1].wait()
        return await write(*args)

    b.client.write_profile = slow
    new = hass.async_create_task(b.start(request, "charge"))
    await asyncio.sleep(0)
    gates[0].set()
    await old
    blocked = not a.plan(request, "charge")[0].ok
    gates[1].set()
    await new
    assert blocked


@pytest.mark.parametrize("delayed", [False, True])
async def test_disk_stays_full_over_a_reload(hass, setup, hass_storage, delayed):  # noqa: F811
    from homeassistant.helpers.storage import Store
    mgr = setup.runtime_data
    await mgr.flush()
    mgr.save_cell("AA01", {})

    async def full(self, data):
        """The disk is full: Home Assistant only logs that."""

    with patch.object(Store, "async_save", full):
        if delayed:
            mgr.hub._written()  # the delayed write counts as done, but failed
        with pytest.raises(HomeAssistantError):
            await mgr.async_stop()
        mgr.detach()
        assert not await hass.config_entries.async_reload(setup.entry_id) or setup.state is not ConfigEntryState.LOADED
    assert "AA01" not in hass_storage[SHARED]["data"]["cells"]
    assert await hass.config_entries.async_reload(setup.entry_id)
    assert "AA01" in setup.runtime_data.data["cells"] and _intact(hass_storage, "AA01")


async def test_batteries_of_a_joining_charger_are_saved_at_once(hass, setup, hass_storage):  # noqa: F811
    entry = _more(hass, 3)
    _put(hass_storage, f"{DOMAIN}.{entry.entry_id}", _old({"AA05": _cell()}, {}))
    with _patched():
        assert await hass.config_entries.async_setup(entry.entry_id)
    assert _intact(hass_storage, "AA05") and entry.entry_id in hass_storage[SHARED]["data"]["moved"]
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("seed", range(8))
async def test_anything_at_the_same_time_loses_no_battery(hass, two, hass_storage, seed):
    """Reload, unload, remove, save and start at random on a slow disk."""
    import asyncio
    from random import Random
    from homeassistant.helpers.storage import Store
    rnd = Random(seed)
    third, fourth, gone = (_more(hass, n) for n in (3, 4, 5))
    for entry, code in ((fourth, "AA90"), (gone, "AA91")):
        _put(hass_storage, f"{DOMAIN}.{entry.entry_id}", _old({code: _cell()}, {}))
    assert await hass.config_entries.async_setup(third.entry_id)
    want = {"AA90", "AA91"}
    load, save = Store.async_load, Store.async_save

    async def slow_load(self):
        await asyncio.sleep(rnd.random() / 200)
        return await load(self)

    async def slow_save(self, data):
        await asyncio.sleep(rnd.random() / 200)
        await save(self, data)

    async def work(entry):
        for _ in range(4):
            what = rnd.choice(("reload", "off", "cell", "cell", "start"))
            if what == "reload":
                await hass.config_entries.async_reload(entry.entry_id)
            elif what == "off":
                await hass.config_entries.async_unload(entry.entry_id)
                await asyncio.sleep(rnd.random() / 100)
                await hass.config_entries.async_setup(entry.entry_id)
            elif entry.state is ConfigEntryState.LOADED:
                if what == "cell":
                    code = f"AA{len(want):02d}"
                    want.add(code)
                    entry.runtime_data.save_cell(code, {})
                else:
                    try:
                        await entry.runtime_data.start([{"slot": rnd.randrange(4), "model": "AA"}], "charge")
                    except HomeAssistantError:
                        pass  # it was unloaded meanwhile
            await asyncio.sleep(rnd.random() / 100)

    entries = [*two, third, fourth]
    with patch.object(Store, "async_load", slow_load), patch.object(Store, "async_save", slow_save):
        async with asyncio.timeout(30):
            await asyncio.gather(*(work(e) for e in entries[:3]), hass.config_entries.async_setup(fourth.entry_id),
                                 hass.config_entries.async_remove(gone.entry_id))
        for entry in entries:
            if entry.state is not ConfigEntryState.LOADED:
                assert await hass.config_entries.async_reload(entry.entry_id)
        await third.runtime_data.flush()
    hub = hub_of(hass)
    assert all(e.runtime_data.hub is hub for e in entries) and hub.starting == {}
    assert _intact(hass_storage, *want) and want <= set(third.runtime_data.data["cells"])
    assert sum(bool(e.runtime_data._care.cancel) for e in entries) == 1
    for entry in (third, fourth):
        assert await hass.config_entries.async_unload(entry.entry_id)
