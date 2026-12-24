import time
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.skyrc_mc3000 import protocol as p
from custom_components.skyrc_mc3000.const import DOMAIN, EVENT_SLOT_FINISHED

from .fake_charger import FakeClient


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    yield


REGISTERED = []


def _fake_register(hass, cb, matcher, mode, *a, **kw):
    REGISTERED.append(cb)
    return lambda: None


@pytest.fixture
async def setup(hass: HomeAssistant):
    FakeClient.instances.clear()
    await async_setup_component(hass, "http", {})
    entry = MockConfigEntry(domain=DOMAIN, title="MC3000", data={"address": "AA:BB:CC:DD:EE:FF"}, unique_id="AA:BB:CC:DD:EE:FF")
    entry.add_to_hass(hass)
    with patch("custom_components.skyrc_mc3000.MC3000Client", FakeClient), \
         patch("custom_components.skyrc_mc3000.manager.POLL_INTERVAL_S", 0.05), \
         patch("custom_components.skyrc_mc3000.manager.VERIFY_INTERVAL_S", 0), \
         patch("custom_components.skyrc_mc3000.manager.STOP_CHECK_S", 0), \
         patch("homeassistant.components.bluetooth.async_setup", return_value=True), \
         patch("homeassistant.components.bluetooth.async_register_callback", side_effect=_fake_register) as reg, \
         patch("homeassistant.components.bluetooth_adapters.async_setup", return_value=True, create=True):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        args = reg.call_args.args
        assert args[2] == {"address": "AA:BB:CC:DD:EE:FF", "connectable": True}
        assert args[3].name == "ACTIVE"
        from custom_components.skyrc_mc3000 import i18n
        entry.runtime_data.t = i18n.GERMAN  # texts are checked in German; English has its own tests
        yield entry
        if hass.config_entries.async_get_entry(entry.entry_id):  # a test may have removed it
            await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def _poll(hass, entry):
    await entry.runtime_data.poll_once()
    await hass.async_block_till_done()


async def test_full_flow(hass: HomeAssistant, setup, hass_ws_client):
    entry = setup
    mgr = entry.runtime_data
    fake = FakeClient.instances[-1]
    notify = async_mock_service(hass, "notify", "mobile_app_test")
    await _poll(hass, entry)

    assert hass.states.get("sensor.mc3000_slot_1_voltage") or hass.states.async_entity_ids("sensor")
    ws = await hass_ws_client(hass)

    await ws.send_json({"id": 1, "type": f"{DOMAIN}/config_save", "settings": {"notify_targets": ["mobile_app_test"]}})
    assert (await ws.receive_json())["success"]

    await ws.send_json({"id": 2, "type": f"{DOMAIN}/cell_series", "model": "AAP", "count": 4, "nominal_mah": 2500})
    res = await ws.receive_json()
    assert res["success"], res
    assert res["result"]["codes"] == ["AAP01", "AAP02", "AAP03", "AAP04"]

    await ws.send_json({"id": 3, "type": f"{DOMAIN}/cell_series", "model": "18", "count": 2, "nominal_mah": 3000})
    assert (await ws.receive_json())["success"]

    # own program of the type (F13): 0.27 C of 2600 mAh -> 700 mA
    types = mgr.types_view()
    t18 = next(t for t in types if t["key"] == "18")
    tpl = next(f for f in t18["functions"] if f["key"] == "charge")["template"]
    t18["programs"] = {"charge": {"name": "Schonend nach Datenblatt", "values": {**tpl, "rate_c": 0.27}},
                       "test": {"std": True}}
    mgr.save_types([{k: v for k, v in t.items() if k not in ("used", "functions", "chemistry")} for t in types])
    await ws.send_json({"id": 4, "type": f"{DOMAIN}/cell_save", "code": "1802", "capacity_mah": 2600})
    res = await ws.receive_json()
    assert res["success"], res

    await ws.send_json({"id": 5, "type": f"{DOMAIN}/plan", "action": "charge",
                        "requests": [{"slot": 0, "cell": "AAP03"}, {"slot": 1, "cell": "AAP04"}]})
    res = await ws.receive_json()
    plans = res["result"]["plans"]
    assert plans[0]["ok"] and not plans[1]["ok"] and "passt nicht" in plans[1]["reason"]

    await ws.send_json({"id": 6, "type": f"{DOMAIN}/start", "action": "charge",
                        "requests": [{"slot": 0, "cell": "AAP03"}, {"slot": 1, "cell": "1802"}]})
    res = await ws.receive_json()
    assert res["success"], res
    r0, r1 = res["result"]["results"]
    assert r0["ok"] and r1["ok"], res
    assert fake.written[0].charge_ma == 1250 and fake.written[0].chem == p.Chem.ENELOOP
    assert fake.written[1].charge_ma == 700  # own program of the type
    assert sorted(fake.started) == [0, 1]

    # same cell twice while running -> refused
    await ws.send_json({"id": 7, "type": f"{DOMAIN}/plan", "action": "charge",
                        "requests": [{"slot": 2, "cell": "AAP03"}]})
    assert "läuft bereits" in (await ws.receive_json())["result"]["plans"][0]["reason"]

    events = []
    hass.bus.async_listen(EVENT_SLOT_FINISHED, lambda e: events.append(e))
    fake.slots[0].capacity_mah = 1900
    fake.slots[0].ir_mohm = 41
    await _poll(hass, entry)
    fake.slots[0].status = p.STATUS_DONE
    await _poll(hass, entry)
    assert events and events[0].data["cell"] == "AAP03"
    assert notify and "AAP03" in notify[0].data["message"]
    cell = mgr.data["cells"]["AAP03"]
    assert cell["cycles"] == 1 and cell["ir"] == [41]
    assert cell["ir_ts"] == [cell["history"][0]["ts"]]
    first_result = cell["history"][0]
    assert mgr.cell_view("AAP03", cell)["ir_mohm"] == 41

    # capacity test on slot 0 again records a test
    fake.slots[0].status = p.STATUS_STANDBY
    await _poll(hass, entry)
    await ws.send_json({"id": 8, "type": f"{DOMAIN}/start", "action": "test",
                        "requests": [{"slot": 0, "cell": "AAP03"}]})
    res = await ws.receive_json()
    assert res["result"]["results"][0]["ok"], res
    assert fake.written[0].cycle_mode == p.CYCLE_C_D_C
    assert cell["history"] == [first_result]
    await _poll(hass, entry)
    fake.slots[0].status = p.STATUS_DISCHARGE
    fake.slots[0].capacity_mah = 1800
    await _poll(hass, entry)
    fake.slots[0].status = p.STATUS_CHARGE
    fake.slots[0].capacity_mah = 1700
    await _poll(hass, entry)
    fake.slots[0].status = p.STATUS_DONE
    await _poll(hass, entry)
    assert mgr.data["cells"]["AAP03"]["tests"][-1]["mah"] == 1800
    assert [row["action"] for row in cell["history"]] == ["test"]

    # chart: own samples with current and amount survive the end of the run
    await ws.send_json({"id": 9, "type": f"{DOMAIN}/curve", "slot": 0})
    cv = await ws.receive_json()
    assert cv["success"], cv
    cv = cv["result"]
    assert cv["points_mv"] and cv["capacity_mah"] == 2500
    phases = [row[4] for row in cv["log"]]
    assert p.STATUS_DISCHARGE in phases and phases[-1] == p.STATUS_DONE
    assert [row[3] for row in cv["log"] if row[4] == p.STATUS_DISCHARGE] == [1800]
    await ws.send_json({"id": 10, "type": f"{DOMAIN}/logs"})
    lg = await ws.receive_json()
    assert lg["success"] and lg["result"]["slots"]["0"]["cell"] == "AAP03"

    await ws.send_json({"id": 11, "type": f"{DOMAIN}/cells"})
    res = await ws.receive_json()
    assert res.get("success"), res
    c = [x for x in res["result"]["cells"] if x["code"] == "AAP03"][0]
    assert c["health_pct"] == 72 and c["weak"] and c["suggest_capacity"] == 1800
    # Eneloop: no recharge date, test by date or after 20 charges (counter reset by the test)
    assert c["due"]["charge_ts"] is None and c["due"]["test_charges_left"] == 20
    li = [x for x in res["result"]["cells"] if x["code"] == "18-02"][0]
    assert li["due"]["charge_ts"] > li["due"]["test_ts"] - 365 * 86400

    # weak warning in plan
    await ws.send_json({"id": 12, "type": f"{DOMAIN}/plan", "action": "charge",
                        "requests": [{"slot": 0, "cell": "AAP03"}]})
    pl = (await ws.receive_json())["result"]["plans"][0]
    assert pl["warnings"] and "Nachprüfung empfohlen (72 %)" in pl["warnings"][0]

    # The second slot is still running. No basic settings may be written.
    from homeassistant.exceptions import HomeAssistantError
    with pytest.raises(HomeAssistantError):
        await mgr.set_beep(False)
    assert fake.basic_writes == 0

    # subscribe pushes state
    await ws.send_json({"id": 13, "type": f"{DOMAIN}/subscribe"})
    assert (await ws.receive_json())["success"]
    ev = await ws.receive_json()
    assert ev["event"]["connected"] is True and len(ev["event"]["slots"]) == 4

    await ws.send_json({"id": 14, "type": f"{DOMAIN}/reminders"})
    rem = (await ws.receive_json())["result"]["reminders"]
    assert any(x["kind"] == "weak" for x in rem)

    # service
    await hass.services.async_call(DOMAIN, "stop", {"slots": [2]}, blocking=True)
    await _poll(hass, setup)
    # beep switch reads first, then writes only beep
    fake.basic.fan = 3
    await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.mc3000_beeps"}, blocking=True)
    assert fake.basic.beep is False and fake.basic.fan == 3


async def test_entities_and_panel(hass: HomeAssistant, setup):
    await _poll(hass, setup)
    ids = sorted(hass.states.async_entity_ids())
    assert "switch.mc3000_beeps" in ids
    # measurement sensors exist but are off by default (recorder load)
    assert hass.states.get("sensor.mc3000_slot_1_voltage") is None
    from homeassistant.helpers import entity_registry as er

    ent = er.async_get(hass).async_get("sensor.mc3000_slot_1_voltage")
    assert ent and ent.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert hass.states.get("sensor.mc3000_slot_1_finish_time") is not None
    assert hass.states.get("sensor.mc3000_slot_2_status").state == "standby"
    assert hass.states.get("binary_sensor.mc3000_connected").state == "on"
    assert "mc3000" in hass.data["frontend_panels"]
    await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.mc3000_beeps"}, blocking=True)
    assert FakeClient.instances[-1].basic.beep is False


async def test_stale_standby_is_checked_after_start(hass: HomeAssistant, setup, hass_ws_client):
    """Charger shows the last Eneloop values, but a 18650 is inserted."""
    mgr = setup.runtime_data
    fake = FakeClient.instances[-1]
    mgr.create_series("AA", 2, 1, 1900)
    mgr.create_series("18", 2, 1, 3000)
    fake.slots[0] = p.SlotStatus(0, 6, 0, 0, p.STATUS_STANDBY, 0, 1430, 0, 2, 25, None, 0)
    fake.live_voltage[0] = 3050
    await _poll(hass, setup)
    ws = await hass_ws_client(hass)

    # stale slot: pre-check skipped, so a wrong number gets through the plan ...
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/plan", "action": "charge",
                        "requests": [{"slot": 0, "cell": "AA01"}]})
    assert (await ws.receive_json())["result"]["plans"][0]["ok"]
    # ... but is stopped right after start, when the real voltage shows
    await ws.send_json({"id": 2, "type": f"{DOMAIN}/start", "action": "charge",
                        "requests": [{"slot": 0, "cell": "AA01"}]})
    res = (await ws.receive_json())["result"]["results"][0]
    assert not res["ok"] and "3,05 V passt nicht" in res["reason"]
    assert fake.slots[0].status == p.STATUS_STANDBY  # stopped
    assert 0 not in mgr.data["sessions"]

    # the right cell runs
    fake.slots[0].capacity_mah = 2
    await ws.send_json({"id": 3, "type": f"{DOMAIN}/start", "action": "charge",
                        "requests": [{"slot": 0, "cell": "1801"}]})
    res = (await ws.receive_json())["result"]["results"][0]
    assert res["ok"], res
    assert mgr.data["sessions"][0]["cell"] == "18-01"


async def test_profile_not_taken_is_stopped(hass: HomeAssistant, setup, hass_ws_client):
    mgr = setup.runtime_data
    fake = FakeClient.instances[-1]
    mgr.create_series("AA", 1, 1, 1900)
    fake.accept_modes = False  # charger keeps running its own program (mode 0)
    await _poll(hass, setup)
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/start", "action": "test",
                        "requests": [{"slot": 0, "cell": "AA01"}]})
    res = (await ws.receive_json())["result"]["results"][0]
    assert not res["ok"] and "nicht übernommen" in res["reason"]
    assert fake.slots[0].status == p.STATUS_STANDBY


async def test_types_editable(hass: HomeAssistant, setup, hass_ws_client):
    mgr = setup.runtime_data
    ws = await hass_ws_client(hass)
    types = [
        {"key": "EneAA", "label": "Eneloop AA", "chem": "eneloop", "mah": 1900},
        {"key": "LaddaAA2450", "label": "LADDA AA 2450", "chem": "eneloop", "mah": 2450},
        {"key": "18", "label": "18650", "chem": "liion", "mah": 3000},
    ]
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/types_save", "types": types})
    assert (await ws.receive_json())["success"]
    await ws.send_json({"id": 2, "type": f"{DOMAIN}/cell_series", "model": "LaddaAA2450", "count": 2})
    res = await ws.receive_json()
    assert res["result"]["codes"] == ["LaddaAA2450-01", "LaddaAA2450-02"]
    assert mgr.data["cells"]["LaddaAA2450-01"]["capacity_mah"] == 2450
    # a used type cannot be removed
    await ws.send_json({"id": 3, "type": f"{DOMAIN}/types_save", "types": types[:1] + types[2:]})
    res = await ws.receive_json()
    assert not res["success"] and "LaddaAA2450-01" in res["error"]["message"]
    await ws.send_json({"id": 4, "type": f"{DOMAIN}/config_get"})
    cfg = (await ws.receive_json())["result"]
    assert [t["used"] for t in cfg["types"]] == [0, 2, 0]
    # plan with lower-case input
    await ws.send_json({"id": 5, "type": f"{DOMAIN}/plan", "action": "charge",
                        "requests": [{"slot": 0, "cell": "laddaaa245001"}]})
    pl = (await ws.receive_json())["result"]["plans"][0]
    assert pl["cell"] == "LaddaAA2450-01" and pl["ok"], pl


async def test_delete_cell(hass: HomeAssistant, setup, hass_ws_client):
    mgr = setup.runtime_data
    mgr.create_series("AA", 3, 1, 1900)
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/cell_delete", "code": "aa02"})
    res = await ws.receive_json()
    assert res["success"], res
    assert sorted(mgr.data["cells"]) == ["AA01", "AA03"]

    mgr.create_series("18", 3, 1, 3000)

    # running cells are refused, unknown codes reported, nothing deleted then
    mgr.data["sessions"][0] = {"cell": "AA01", "model": "AA", "action": "charge", "started": 0}
    await ws.send_json({"id": 3, "type": f"{DOMAIN}/cell_delete", "codes": ["AA01", "AA03"]})
    res = await ws.receive_json()
    assert not res["success"] and "AA01" in res["error"]["message"]
    await ws.send_json({"id": 4, "type": f"{DOMAIN}/cell_delete", "codes": ["AA09"]})
    res = await ws.receive_json()
    assert not res["success"] and "Nicht gefunden" in res["error"]["message"]
    assert "AA03" in mgr.data["cells"]

    await ws.send_json({"id": 5, "type": f"{DOMAIN}/cell_delete", "codes": ["AA03", "18-01", "18-02"]})
    res = await ws.receive_json()
    assert res["result"]["deleted"] == ["AA03", "18-01", "18-02"]
    assert sorted(mgr.data["cells"]) == ["18-03", "AA01"]


async def _restart(hass, entry, while_off=None, offline_s: float = 5):
    """Stop the integration, let the charger go on, start it again later."""
    old = FakeClient.instances[-1]
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    if while_off:
        while_off(old)
    later = time.time() + offline_s
    with patch("custom_components.skyrc_mc3000.manager._now", lambda: later):
        orig_init = FakeClient.__init__

        def init(self, *a, **kw):
            orig_init(self, *a, **kw)
            self.slots, self.written = old.slots, old.written

        with patch.object(FakeClient, "__init__", init):
            assert await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()
        await _poll(hass, entry)
    return FakeClient.instances[-1]


@pytest.mark.parametrize("ha_off_at_discharge_end", [False, True])
async def test_restart_during_capacity_test(hass: HomeAssistant, setup, ha_off_at_discharge_end):
    entry = setup
    mgr = entry.runtime_data
    mgr.create_series("AA", 1, 1, 1900)
    fake = FakeClient.instances[-1]
    await _poll(hass, entry)
    res = await mgr.start([{"slot": 0, "cell": "AA01"}], "test")
    assert res[0]["ok"], res
    fake.slots[0].status = p.STATUS_DISCHARGE
    fake.slots[0].capacity_mah = 900
    await _poll(hass, entry)

    if ha_off_at_discharge_end:
        # HA is off for 10 min while the discharge ends and recharging starts
        def charger_goes_on(f):
            f.slots[0].status = p.STATUS_CHARGE
            f.slots[0].capacity_mah = 200

        fake = await _restart(hass, entry, charger_goes_on, offline_s=600)
        mgr = entry.runtime_data
    else:
        fake = await _restart(hass, entry)
        mgr = entry.runtime_data
        assert mgr.data["sessions"][0]["max_dis"] == 900  # counters survived
        fake.slots[0].capacity_mah = 1800
        await _poll(hass, entry)
        fake.slots[0].status = p.STATUS_CHARGE
        fake.slots[0].capacity_mah = 200
        await _poll(hass, entry)

    fake.slots[0].status = p.STATUS_DONE
    fake.slots[0].capacity_mah = 2200
    await _poll(hass, entry)
    cell = mgr.data["cells"]["AA01"]
    assert 0 not in mgr.data["sessions"]
    last = cell["history"][-1]
    if ha_off_at_discharge_end:
        # NiMH: the recharge is no measure of capacity, so no result
        assert cell.get("tests", []) == []
        assert "nicht sicher" in last["note"]
    else:
        test = cell["tests"][-1]
        assert test["ts"] > 0 and test["mah"] == 1800 and not test.get("estimated")
        assert test["conditions"]["discharge_ma"] == res[0]["params"]["discharge_ma"]
        assert "temp_c" in test["conditions"]
        assert "note" not in last


async def test_li_estimate_from_final_charge(hass: HomeAssistant, setup):
    entry = setup
    mgr = entry.runtime_data
    mgr.create_series("18", 1, 1, 3000)
    fake = FakeClient.instances[-1]
    fake.slots[1].voltage_mv = 3700
    await _poll(hass, entry)
    res = await mgr.start([{"slot": 1, "cell": "18-01"}], "test")
    assert res[0]["ok"], res
    fake.slots[1].status = p.STATUS_DISCHARGE
    fake.slots[1].capacity_mah = 1000
    await _poll(hass, entry)

    def end_of_discharge_missed(f):
        f.slots[1].status = p.STATUS_DONE
        f.slots[1].capacity_mah = 2900  # final recharge

    await _restart(hass, entry, end_of_discharge_missed, offline_s=600)
    mgr = entry.runtime_data
    t = mgr.data["cells"]["18-01"]["tests"][-1]
    assert t["ts"] > 0 and t["mah"] == 2900 and t["estimated"] is True
    assert t["conditions"]["charge_cut_mv"] == 4200
    assert "geschätzt" in mgr.data["cells"]["18-01"]["history"][-1]["note"]


async def test_run_finished_while_ha_was_off(hass: HomeAssistant, setup):
    """Charge finishes during the restart: the session must still close."""
    entry = setup
    mgr = entry.runtime_data
    mgr.create_series("AA", 1, 1, 1900)
    fake = FakeClient.instances[-1]
    await _poll(hass, entry)
    res = await mgr.start([{"slot": 0, "cell": "AA01"}], "charge")
    assert res[0]["ok"]
    def done(f):
        f.slots[0].status = p.STATUS_DONE
        f.slots[0].capacity_mah = 1500

    fake = await _restart(hass, entry, done, offline_s=900)
    mgr = entry.runtime_data
    assert 0 not in mgr.data["sessions"]
    assert mgr.data["cells"]["AA01"]["cycles"] == 1


async def test_ignored_profile_detected_by_current(hass: HomeAssistant, setup):
    """Seen live: slot 1 kept its old 950 mA program, same type and mode."""
    mgr = setup.runtime_data
    fake = FakeClient.instances[-1]
    mgr.create_series("AAP", 2, 1, 2500)
    fake.slots[1] = p.SlotStatus(1, 6, 0, 0, 0, 0, 1300, 0, 0, 24, None, 0)
    fake.stored[0] = (int(p.Chem.ENELOOP), 0, 950)
    fake.ignore_write.add(0)
    await _poll(hass, setup)
    res = await mgr.start([{"slot": 0, "cell": "AAP01"}, {"slot": 1, "cell": "AAP02"}], "charge")
    assert not res[0]["ok"] and "950 mA statt 1250 mA" in res[0]["reason"], res[0]
    assert res[1]["ok"], res[1]
    assert fake.slots[0].status == p.STATUS_STANDBY
    assert fake.slots[1].current_ma == 1250


def test_current_verdict():
    from custom_components.skyrc_mc3000.manager import _current_verdict

    st = p.SlotStatus(0, 6, 0, 0, p.STATUS_CHARGE, 0, 1430, 949, 1, 27, None, 0)
    assert _current_verdict("ni", st, 950, False) == "ok"
    st.current_ma = 219
    assert _current_verdict("ni", st, 950, False) == "wait"
    st.current_ma = 1500
    assert _current_verdict("ni", st, 950, False) == "high"
    li = p.SlotStatus(0, 0, 0, 0, p.STATUS_CHARGE, 0, 4150, 300, 1, 27, None, 0)
    assert _current_verdict("li", li, 1500, False) == "ok"  # CV phase
    st.current_ma = 600
    assert _current_verdict("ni", st, 1250, True) == "ok"  # power limited


def test_current_verdict_soft_charge():
    from custom_components.skyrc_mc3000.manager import _current_verdict

    # Samsung at 2.82 V: the charger soft-charges with 150 mA instead of 920 mA
    li = p.SlotStatus(0, 0, 0, 0, p.STATUS_CHARGE, 0, 2820, 150, 1, 27, None, 0)
    assert _current_verdict("li", li, 920, False) == "soft"  # keep reading, then ok
    li.current_ma = 0
    assert _current_verdict("li", li, 920, False) == "wait"  # nothing flows yet
    li.voltage_mv, li.current_ma = 3600, 150
    assert _current_verdict("li", li, 920, False) == "wait"  # normal range: too low
    li.voltage_mv, li.current_ma = 2820, 2000
    assert _current_verdict("li", li, 920, False) == "high"


def test_deep_discharge_hint():
    from custom_components.skyrc_mc3000 import rules as r

    r.set_models([dict(t) for t in r.DEFAULT_TYPES])
    li, ni = r.MODELS["18"], r.MODELS["AA"]
    assert "Tiefentladen" in r.voltage_reason(2310, li)
    assert "Tiefentladen" not in r.voltage_reason(4400, li)
    assert "Tiefentladen" not in r.voltage_reason(300, ni)


async def test_multiple_active_entries_stop_before_load(hass):
    from custom_components.skyrc_mc3000 import async_setup_entry
    from homeassistant.exceptions import ConfigEntryError

    entries = [MockConfigEntry(domain=DOMAIN, data={"address": addr}, unique_id=addr)
               for addr in ("AA:BB:CC:DD:EE:01", "AA:BB:CC:DD:EE:02")]
    for item in entries:
        item.add_to_hass(hass)
    with patch("custom_components.skyrc_mc3000.MC3000Manager") as manager:
        for item in entries:
            with pytest.raises(ConfigEntryError) as exc:
                await async_setup_entry(hass, item)
            assert exc.value.translation_key == "multiple_chargers"
        manager.assert_not_called()


async def test_replace_charger_keeps_history(hass, setup):
    from homeassistant.helpers import entity_registry as er

    entry = setup
    registry = er.async_get(hass)
    def entity_ids():
        return {e.entity_id for e in er.async_entries_for_config_entry(registry, entry.entry_id)}

    ids = entity_ids()
    assert ids
    manager = entry.runtime_data
    manager.data["cells"]["AA01"] = {"model": "AA", "tests": [{"ts": 1, "mah": 1800}]}
    manager._archive.append("AA01", "tests", {"points": []})
    flow = hass.config_entries.flow
    result = await flow.async_init(DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id})
    result = await flow.async_configure(result["flow_id"], {"address": "bad"})
    assert result["errors"] == {"address": "invalid_address"}
    result = await flow.async_configure(result["flow_id"], {"address": "11-22-33-44-55-66"})
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.unique_id == entry.data["address"] == "11:22:33:44:55:66"
    assert entry.runtime_data is not manager
    assert entry.runtime_data.data["cells"]["AA01"]["tests"] == [{"ts": 1, "mah": 1800}]
    assert (await entry.runtime_data.export_curves())["AA01"] == {"tests": [{"points": []}]}
    assert ids == entity_ids()


async def test_selected_charger_reloads_with_disabled_alternative(hass, setup):
    from homeassistant.config_entries import ConfigEntryDisabler

    other = MockConfigEntry(domain=DOMAIN, data={"address": "11:22:33:44:55:66"},
                            unique_id="11:22:33:44:55:66", disabled_by=ConfigEntryDisabler.USER)
    other.add_to_hass(hass)
    assert await hass.config_entries.async_reload(setup.entry_id)
    assert hass.config_entries.async_loaded_entries(DOMAIN) == [setup]
    assert hass.config_entries.async_get_entry(other.entry_id) is other


async def test_replace_during_start_is_blocked(hass, setup):
    flow = hass.config_entries.flow
    result = await flow.async_init(DOMAIN, context={"source": "reconfigure", "entry_id": setup.entry_id})
    async with setup.runtime_data.start_lock:
        result = await flow.async_configure(result["flow_id"], {"address": "11:22:33:44:55:66"})
    assert result["reason"] == "not_idle"
    assert setup.data["address"] == "AA:BB:CC:DD:EE:FF"


async def test_private_diagnostics(hass, setup):
    import json
    from types import SimpleNamespace
    from unittest.mock import Mock
    from homeassistant.components import bluetooth
    from custom_components.skyrc_mc3000.diagnostics import async_get_config_entry_diagnostics

    mgr = setup.runtime_data
    await _poll(hass, setup)
    mgr.last_error = "Sensitive communication text"
    mgr.data["errors"].append({"text": "Personal note"})
    from dataclasses import replace
    mgr.client.slots[0] = replace(mgr.client.slots[0], status=137)
    await _poll(hass, setup)
    await _poll(hass, setup)
    mgr._on_disconnect()
    adv = SimpleNamespace(source="Private proxy", rssi=-61)
    with patch.object(bluetooth, "async_last_service_info", return_value=adv), \
         patch.object(bluetooth, "async_scanner_by_source", return_value=Mock(spec=bluetooth.BaseHaRemoteScanner)):
        data = await async_get_config_entry_diagnostics(hass, setup)
    assert data["last_advertisement"].pop("time")
    assert data["last_advertisement"] == {"receiver": "proxy", "rssi_dbm": -61}
    assert data["firmware"] == "1.18"
    stats = data["since_setup"]
    assert stats["last_connected"] and stats["last_reading"]
    assert stats["last_disconnect"] and stats["disconnect_count"] == 1
    assert len(stats["recent_errors"]) == 1
    assert stats["recent_errors"][0]["slot"] == 1
    assert stats["recent_errors"][0]["reason"] == p.ERROR_TEXT_DE["battery_temp_high"]
    for secret in (adv.source, setup.unique_id, setup.entry_id, mgr.last_error, "Personal note"):
        assert secret not in json.dumps(data)
    for _ in range(12):
        mgr.diagnostic_events.append((100, "Test", None))
    with patch.object(bluetooth, "async_last_service_info", return_value=None):
        data = await async_get_config_entry_diagnostics(hass, setup)
    assert len(data["since_setup"]["recent_errors"]) == 10
    # no advertisement while linked: the last one stays, with its time
    assert data["last_advertisement"]["rssi_dbm"] == -61 and data["last_advertisement"]["time"]


async def test_declined_capacity_is_per_cell_and_test(hass, setup, hass_ws_client):
    mgr = setup.runtime_data
    mgr.create_series("18", 2, 1, 3000)
    for code in ("18-01", "18-02"):
        cell = mgr.data["cells"][code]
        cell["tests"] = [{"ts": 1700000000.25, "mah": 2693}]
        assert mgr.cell_view(code, cell)["suggest_capacity"] == 2700
    ws = await hass_ws_client(hass)
    request = {"type": f"{DOMAIN}/cell_decline_capacity", "code": "18-01",
               "ts": 1700000000.25, "mah": 2693}
    await ws.send_json({"id": 1, **request})
    assert (await ws.receive_json())["success"]
    assert await hass.config_entries.async_reload(setup.entry_id)
    mgr = setup.runtime_data
    cell = mgr.data["cells"]["18-01"]
    assert cell["nominal_mah"] == cell["capacity_mah"] == 3000
    assert mgr.cell_view("18-01", cell)["suggest_capacity"] is None
    assert mgr.cell_view("18-02", mgr.data["cells"]["18-02"])["suggest_capacity"] == 2700
    cell["tests"].append({"ts": 1700000001.25, "mah": 2693})
    await ws.send_json({"id": 2, **request})
    assert not (await ws.receive_json())["success"]
    assert mgr.cell_view("18-01", cell)["suggest_capacity"] == 2700


async def test_health_cache_changes(hass, setup):
    from custom_components.skyrc_mc3000 import rules
    mgr = setup.runtime_data
    mgr.create_series("AA", 4, 1, 2000)
    mgr.create_series("AAP", 1, 1, 2400)
    cells = mgr.data["cells"]
    for key in ("AA02", "AA03", "AA04"):
        cells[key]["ir"] = [40]
    cells["AA01"]["ir"] = [61, 61, 39]
    cells["AA01"]["tests"] = [{"ts": 1, "mah": 1800}]
    with patch("custom_components.skyrc_mc3000.rules.group_medians",
               wraps=rules.group_medians) as calc:
        assert mgr.cells_index()["AA01"]["weak"]
        mgr.cells_index()
        mgr.cell_view("AA01", cells["AA01"])
        assert calc.call_count == 2
        mgr.delete_cells(["AA04"])
        assert not mgr.cells_index()["AA01"]["weak"]
        assert calc.call_count == 3
        assert mgr.save_cell("AA01", {"nominal_mah": 3000})["health_pct"] == 60
        mgr.save_config({"weak_ir_type_hits": 3}, None)
        mgr.cells_index()
        assert calc.call_count == 6
        mgr.save_types(mgr.data["types"])
        mgr.cells_index()
        assert calc.call_count == 8


async def test_last_result_replaces_only_its_cell(hass, setup):
    mgr = setup.runtime_data
    mgr.create_series("AA", 2, 1, 2000)
    cells = mgr.data["cells"]
    for cell in cells.values():
        cell["history"] = [{"result": "error", "energy_wh": 19, "error": "old"}]
    session = {"cell": "AA01", "action": "charge", "seen_working": True}
    mgr.data["sessions"][0] = session
    assert cells["AA01"]["history"][0]["energy_wh"] == 19
    mgr.power_lost()
    assert len(cells["AA01"]["history"]) == 1
    last = cells["AA01"]["history"][0]
    assert last["result"] == "aborted" and "error" not in last and "energy_wh" not in last
    assert cells["AA02"]["history"][0]["energy_wh"] == 19
    await _restart(hass, setup)
    assert setup.runtime_data.data["cells"]["AA01"]["history"] == [last]


async def test_resistance_details_only_selected_cell(hass, setup, hass_ws_client):
    mgr = setup.runtime_data
    mgr.create_series("AA", 2, 1, 2000)
    cell = mgr.data["cells"]["AA01"]
    cell.update(ir=[41, 42], ir_ts=[None, 123])
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/cell_resistance", "code": "AA01"})
    assert (await ws.receive_json())["result"] == {"values": [41, 42], "dates": [None, 123]}
    await ws.send_json({"id": 2, "type": f"{DOMAIN}/cell_resistance", "code": "AA02"})
    assert (await ws.receive_json())["result"] == {"values": [], "dates": []}


async def test_view_specific_data(hass, setup, hass_ws_client):
    mgr = setup.runtime_data
    mgr.save_cell("AA01", {})
    mgr.data["cells"]["AA01"].update(tests=[{"ts": 1, "mah": 1800}], ir=[41, 42])
    mgr.last_logs = {0: {"log": [[1]]}, 1: {"log": [[2]]}}
    ws = await hass_ws_client(hass)

    async def request(n, method, **extra):
        await ws.send_json({"id": n, "type": f"{DOMAIN}/{method}", **extra})
        response = await ws.receive_json()
        assert response["success"], response
        return response["result"]

    summary = (await request(1, "cells", compact=True))["cells"][0]
    assert summary["health_pct"] and not {"tests", "history", "ir_series", "overrides"} & summary.keys()
    detail = await request(2, "cell_resistance", details=True, code="AA01")
    assert detail["cell"]["tests"][0]["mah"] == 1800 and detail["values"] == [41, 42]
    assert "advice" not in summary and detail["cell"]["advice"]["level"] == "unknown"
    assert set((await request(3, "logs", slot=1))["slots"]) == {"1"}
    assert set(await request(4, "config_get", view="cells")) == {"settings", "types"}
    assert set(await request(5, "config_get", view="settings")) == {"settings", "chemistries", "device_texts", "unlabeled_stats"}
    assert set(await request(6, "config_get", view="rules")) == {"settings", "chemistries", "rules", "program_order"}


async def test_live_messages_skip_unchanged_data(hass, setup, hass_ws_client):
    mgr = setup.runtime_data
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/subscribe", "changes_only": True, "panel": True})
    assert (await ws.receive_json())["success"]
    first = (await ws.receive_json())["event"]
    assert {"cells", "models", "slots", "reminder_count"} <= first.keys()
    mgr._notify_listeners()
    live = (await ws.receive_json())["event"]
    assert "slots" in live and not {"cells", "models", "reminder_count"} & live.keys()
    mgr.save_cell("AA01", {})
    for _ in range(10):
        update = (await ws.receive_json())["event"]
        if "cells" in update:
            break
    assert "AA01" in update["cells"] and "models" not in update
    await ws.send_json({"id": 2, "type": "unsubscribe_events", "subscription": 1})
    await ws.receive_json()


async def test_ram_no_test_prompts(hass, setup, monkeypatch):
    from dataclasses import replace
    from custom_components.skyrc_mc3000 import rules

    mgr = setup.runtime_data
    mgr.save_cell("AA01", {})
    monkeypatch.setitem(rules.MODELS, "AA", replace(rules.MODELS["AA"], chemistry="ram", family=rules.FAMILY_LI))
    c = mgr.data["cells"]["AA01"]
    c["created"] = 1
    assert mgr.next_due(c)["test_ts"] is None
    assert mgr.cells_index()["AA01"]["suggest"] != "test"
    assert not any(m["kind"] == "test" for m in mgr.reminders())


async def test_sort_summary_matches_details(hass, setup):
    from custom_components.skyrc_mc3000 import health

    mgr = setup.runtime_data
    mgr.create_series("AA", 4, 1, 2000)
    cells = mgr.data["cells"]
    current = cells["AA01"]
    peers = list(cells.values())[1:]
    for peer in peers:
        peer["ir"] = [40, 41]
    for ir, values, expected in (
        ([], [], "unknown"),
        ([40], [1500], "normal"),
        ([40], [1300], "check"),
        ([40], [1300, 1300], "limited"),
        ([61, 61], [1300, 1300], "retire"),
        ([40]*10+[61]*3, [1300, 1300], "retire"),
    ):
        current.update(ir=ir, tests=[{"mah":v, "ts":1} for v in values])
        mgr._health_cache.clear()
        summary = mgr.cell_view("AA01", current, overview=True)
        assert summary["level"] == health.advice(current, peers, mgr.data["rules"])["level"] == expected
        assert not {"tests", "history", "_median", "advice"} & summary.keys()
        assert summary["last_used"] is None
    current["history"] = [{"ts":123, "result":"aborted"}]
    assert mgr.cell_view("AA01", current, overview=True)["last_used"] == 123
