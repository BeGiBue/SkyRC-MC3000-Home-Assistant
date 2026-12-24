"""NiZn programs (public issue #6)."""
from dataclasses import replace
import json
from time import time as mgr_time
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.skyrc_mc3000 import protocol as p, rules as r
from custom_components.skyrc_mc3000.client import ChargerNotConnected, MC3000Client
from custom_components.skyrc_mc3000.diagnostics import async_get_config_entry_diagnostics
from custom_components.skyrc_mc3000.i18n import load_translator

from .fake_charger import FakeClient
from .test_integration import _custom, _poll, setup  # noqa: F401 (fixtures)


@pytest.mark.parametrize("name", list(r.CHEM_BY_NAME))
def test_keep_voltage(name):
    key, chem = r.CHEM_BY_NAME[name]
    c = r.CHEMISTRIES[key]
    model = r.BatteryModel(key="x", label="x", family=c.family, chem=chem, default_mah=1600, chemistry=key)
    for action in c.actions:
        raw = p.build_profile(1, r.compute_params(model, 1600, action))
        keep = int.from_bytes(raw[24:26], "big")
        if name == "nizn":
            assert keep == 1200
        else:
            assert keep == 0 if name == "ram" else keep > 0


@pytest.mark.parametrize("name", list(r.CHEM_BY_NAME))
def test_program_numbers(name):
    """NiZn has no break-in, the charger counts the later programs one less (#6)."""
    key, chem = r.CHEM_BY_NAME[name]
    c = r.CHEMISTRIES[key]
    model = r.BatteryModel(key="x", label="x", family=c.family, chem=chem, default_mah=1600, chemistry=key)
    for action in c.actions:
        params = r.compute_params(model, 1600, action)
        raw = p.build_profile(1, params)
        assert raw[3] == chem
        want = {p.Mode.DISCHARGE: 2, p.Mode.CYCLE: 3} if name == "nizn" else {}
        assert raw[4] == want.get(params.mode, params.mode)
        # the answer of the charger means the same program again
        frame = bytes([p.HEADER, p.Op.STATUS, 0, raw[3], raw[4], 0, 1]) + bytes(13)
        st = p.parse_status(frame)
        assert (st.chem, st.mode, st.mode_code) == (chem, params.mode, raw[4])


def test_nizn_never_gets_the_number_of_a_missing_program():
    model = r.BatteryModel(key="x", label="x", family=r.FAMILY_LI, chem=p.Chem.NIZN, default_mah=1600, chemistry="nizn")
    params = r.compute_params(model, 1600, "charge")
    params.mode = p.Mode.STORAGE
    with pytest.raises(ValueError):
        p.build_profile(1, params)


@pytest.mark.parametrize(("action", "status", "text"), [
    ("discharge", p.STATUS_CHARGE, "Lader lädt, statt zu entladen"),
    ("charge", p.STATUS_DISCHARGE, "Lader entlädt, statt zu laden"),
])
async def test_opposite_of_the_program_is_stopped(hass, setup, action, status, text):  # noqa: F811
    """At the start and later on, whatever number the charger reports."""
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    mgr.save_cell("AA01", {})
    await _poll(hass, setup)
    start = fake.start
    request = [{"slot": 0, "cell": "AA01"}]

    async def opposite(mask):
        await start(mask)
        fake.slots[0].status = status

    fake.start = opposite
    res = (await mgr.start(request, action))[0]
    assert not res["ok"] and res["reason"] == f"{text}. Gestoppt."
    assert not mgr.data["sessions"] and fake.slots[0].status == p.STATUS_STANDBY
    # a single stray reading at the start does not matter
    read, right = fake.get_status, {"charge": p.STATUS_CHARGE, "discharge": p.STATUS_DISCHARGE}[action]

    async def once(slot):
        got = await read(slot)
        if slot == 0 and got.status == status:
            fake.slots[0].status = right
        return got

    fake.get_status = once
    assert (await mgr.start(request, action))[0]["ok"]
    fake.start, fake.get_status = start, read
    right = fake.slots[0].status
    for now in (status, right, status, right):  # single stray readings
        mgr._track(0, None, replace(fake.slots[0], status=now))
    assert not mgr.data["sessions"][0].get("stop_pending") and not mgr.data["errors"]
    fake.slots[0].status = status
    for _ in range(4):
        await _poll(hass, setup)
    assert text in mgr.data["errors"][-1]["text"]
    assert fake.slots[0].status == p.STATUS_STANDBY and mgr.data["cells"]["AA01"]["history"][-1]["result"] == "stopped"


async def test_program_started_by_hand_is_left_alone(hass, setup):  # noqa: F811
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    mgr.save_cell("AA01", {})
    await _poll(hass, setup)
    assert (await mgr.start([{"slot": 0, "cell": "AA01"}], "charge"))[0]["ok"]
    fake.slots[0].status, fake.slots[0].mode = p.STATUS_DISCHARGE, p.Mode.DISCHARGE
    for _ in range(3):
        await _poll(hass, setup)
    assert fake.slots[0].status == p.STATUS_DISCHARGE and not mgr.data["errors"]


async def test_nizn_cycle_started_by_hand_is_left_alone(hass, setup):  # noqa: F811
    """It has the number that 2.0.0b2 sent for a discharge."""
    mgr = setup.runtime_data
    model = r.BatteryModel(key="x", label="x", family=r.FAMILY_LI, chem=p.Chem.NIZN, default_mah=1600, chemistry="nizn")
    params = r.compute_params(model, 1600, "discharge").to_dict()
    st = p.SlotStatus(0, p.Chem.NIZN, p.Mode.CYCLE, 0, p.STATUS_CHARGE, 60, 1700, 800, 10, 24, None, 0, 3)
    with patch.dict(r.MODELS, {"x": model}):
        for code, stopped in ((2, False), (None, True)):
            sess = {"cell": None, "model": "x", "action": "discharge", "started": mgr_time(), "params": params,
                    "seen_working": True, **({"mode_code": code} if code else {})}
            mgr.data["sessions"][0] = sess
            for _ in range(3):
                mgr._track(0, None, st)
            assert bool(sess.get("stop_pending")) is stopped
        mgr.data["sessions"].clear()


async def test_running_nizn_discharge_of_beta_2_is_stopped(hass, setup):  # noqa: F811
    """Confirmed before the update, in fact it is a cycle."""
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    model = r.BatteryModel(key="x", label="x", family=r.FAMILY_LI, chem=p.Chem.NIZN, default_mah=1600, chemistry="nizn")
    params = r.compute_params(model, 1600, "discharge").to_dict()
    with patch.dict(r.MODELS, {"x": model}):
        mgr.data["sessions"][0] = {"cell": None, "model": "x", "action": "discharge", "started": mgr_time(), "params": params, "seen_working": True}
        st = fake.slots[0]
        st.chem, st.mode, st.mode_code, st.status, st.voltage_mv, st.current_ma = p.Chem.NIZN, p.Mode.CYCLE, 3, p.STATUS_CHARGE, 1700, 800
        for _ in range(4):
            await _poll(hass, setup)
        assert st.status == p.STATUS_STANDBY and "statt zu entladen" in mgr.data["errors"][-1]["text"]


async def test_nizn_run_with_the_old_number_is_stopped(hass, setup):  # noqa: F811
    """Started as "Entladen" before the update, the charger runs a cycle."""
    model = r.BatteryModel(key="x", label="x", family=r.FAMILY_LI, chem=p.Chem.NIZN, default_mah=1600, chemistry="nizn")
    params = r.compute_params(model, 1600, "discharge")
    raw = bytes([p.HEADER, p.Op.STATUS, 0, p.Chem.NIZN, 3, 0, p.STATUS_CHARGE, 0, 9, 6, 164, 1, 44]) + bytes(7)
    st = p.parse_status(raw)
    with patch.dict(r.MODELS, {"x": model}):
        sess = {"params": params.to_dict(), "model": "x", "action": "discharge"}
        assert setup.runtime_data._late_check(sess, st) == ("Lader hat das Programm nicht übernommen", True)


@pytest.mark.parametrize("name", ["liion", "lihv", "lifepo4", "lto", "naion"])
def test_storage_voltage_is_sent_as_charge_end(name):
    """As SkyRC's own programs do, otherwise the charger may charge to full."""
    key, chem = r.CHEM_BY_NAME[name]
    c = r.CHEMISTRIES[key]
    model = r.BatteryModel(key="x", label="x", family=c.family, chem=chem, default_mah=1600, chemistry=key)
    target = c.storage_mv[1]  # not the default, the rule counts
    rules = {f"{key}_storage_mv": target}
    raw = p.build_profile(1, r.compute_params(model, 1600, "storage", rules))
    assert int.from_bytes(raw[11:13], "big") == int.from_bytes(raw[24:26], "big") == target
    for action in c.actions:
        if action != "storage":
            assert r.compute_params(model, 1600, action, rules).charge_cut_mv == c.charge_mv[0]


async def _failed(hass, entry):
    data = await async_get_config_entry_diagnostics(hass, entry)
    return data["since_setup"]["last_failed_start"], json.dumps(data)


async def test_failed_start_in_diagnostics(hass, setup):  # noqa: F811
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    mgr.save_cell("AA01", {"note": "Personal note"})
    await _poll(hass, setup)
    assert (await _failed(hass, setup))[0] is None

    async def silent(mask):
        """The charger takes the command, but the slot stays idle."""

    start, fake.start = fake.start, silent
    res = await mgr.start([{"slot": 0, "cell": "AA01"}], "test")
    assert not res[0]["ok"]
    failed, text = await _failed(hass, setup)
    assert failed["time"]
    assert (failed["slot"], failed["program"], failed["reason"]) == (1, "test", "Schacht ist nicht angelaufen")
    assert failed["program_acknowledged"] is True
    assert failed["sent"] == {**fake.written[0].to_dict(), "mode_code": 1}
    assert failed["start_acknowledged"] is False and failed["unanswered_reads"] == 0
    assert failed["before"]["voltage_mv"] == 1280 and failed["before"]["status"] == p.STATUS_STANDBY
    assert len(failed["readings"]) > 1
    assert failed["readings"][-1]["status"] == p.STATUS_STANDBY and failed["readings"][-1]["voltage_mv"] == 1280
    for secret in ("AA01", "Personal note", setup.unique_id, setup.entry_id):
        assert secret not in text

    # a start that works keeps the last failure and leaves nothing behind
    fake.start = start
    assert (await mgr.start([{"slot": 0, "cell": "AA01"}], "charge"))[0]["ok"]
    assert (await _failed(hass, setup))[0] == failed
    assert mgr._start_trace == {}
    good = (await async_get_config_entry_diagnostics(hass, setup))["since_setup"]["last_successful_start"]
    assert good["program"] == "charge" and "reason" not in good and "model" not in good
    assert good["sent"]["mode_code"] == 0 and good["readings"][-1]["status"] == p.STATUS_CHARGE
    text = json.dumps(good)
    for secret in ("AA01", "Personal note", setup.unique_id, setup.entry_id):
        assert secret not in text


async def test_failed_start_hides_own_names_and_addresses(hass, setup):  # noqa: F811
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    next(t for t in mgr.data["types"] if t["key"] == "AA")["label"] = "Omas (Akkus)"
    r.set_models(mgr.data["types"])
    mgr.save_cell("AA01", {})
    await _poll(hass, setup)
    fake.live_voltage[0] = 3700
    assert "Omas" in (await mgr.start([{"slot": 0, "cell": "AA01"}], "charge"))[0]["reason"]
    failed, text = await _failed(hass, setup)
    assert "passt nicht zu" in failed["reason"] and "Omas" not in text

    fake.write_profile = AsyncMock(side_effect=ChargerNotConnected("AA:BB:CC:DD:EE:FF"))
    fake.slots[0].status, fake.slots[0].voltage_mv = p.STATUS_STANDBY, 1280
    await _poll(hass, setup)
    await mgr.start([{"slot": 0, "cell": "AA01"}], "charge")
    failed, text = await _failed(hass, setup)
    assert failed["reason"] == "Lader antwortet nicht" and "AA:BB" not in text
    assert failed["program_acknowledged"] is False and failed["readings"] == []


@pytest.mark.parametrize(("mv", "ma"), [(3795, 400), (3800, 60), (3650, 1500)])
async def test_storage_near_its_target_is_no_fault(hass, setup, mv, ma):  # noqa: F811
    """The current falls on purpose shortly before the storage voltage."""
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    mgr.save_cell("18-01", {})
    fake.slots[1].voltage_mv = mv
    await _poll(hass, setup)
    start = fake.start

    async def limited(mask):
        await start(mask)
        fake.slots[1].current_ma = min(ma, fake.written[1].charge_ma)

    fake.start = limited
    res = await mgr.start([{"slot": 1, "cell": "18-01"}], "storage")
    assert res[0]["ok"], res[0]["reason"]
    late = {**mgr.data["sessions"][1]}
    assert mgr._late_check(late, fake.slots[1]) == (None, True)


@pytest.mark.parametrize(("mv", "seconds", "fine"), [(3800, 3, True), (3650, 3, False), (3800, 4000, False)])
async def test_storage_done_at_once(hass, setup, mv, seconds, fine):  # noqa: F811
    """Fine at the target. Elsewhere it is the old status of a lost start."""
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    mgr.save_cell("18-01", {})
    fake.slots[1].voltage_mv = mv
    await _poll(hass, setup)

    async def done(mask):
        fake.slots[1].status, fake.slots[1].time_s = p.STATUS_DONE, seconds

    fake.start = done
    assert (await mgr.start([{"slot": 1, "cell": "18-01"}], "storage"))[0]["ok"] is fine


async def test_storage_still_stops_a_weak_or_ignored_profile(hass, setup):  # noqa: F811
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    mgr.save_cell("18-01", {})
    fake.slots[1].voltage_mv = 3500
    await _poll(hass, setup)
    start = fake.start

    async def weak(mask):
        await start(mask)
        fake.slots[1].current_ma = 200

    fake.start = weak
    assert not (await mgr.start([{"slot": 1, "cell": "18-01"}], "storage"))[0]["ok"]


async def test_diagnostics_show_a_silent_charger(hass, setup):  # noqa: F811
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    mgr.save_cell("AA01", {})
    await _poll(hass, setup)

    async def acknowledged(mask):
        fake.get_status = AsyncMock(side_effect=TimeoutError)
        return True

    fake.start = acknowledged
    assert not (await mgr.start([{"slot": 0, "cell": "AA01"}], "charge"))[0]["ok"]
    failed, _ = await _failed(hass, setup)
    assert failed["start_acknowledged"] is True
    assert failed["unanswered_reads"] > 1 and failed["readings"] == []


async def test_start_reports_the_ack():
    """No ack or a broken wait is no error: the slots are checked afterwards."""
    client = MC3000Client(lambda: None, "test")
    client._write = AsyncMock()
    client._queue.put_nowait(b"old answer")
    ack = bytes([15, 5, 2, 240, 255, 255]) + bytes(14)

    async def answer(data):
        client._queue.put_nowait(bytes([15, 5, 1, 240]) + bytes(16))  # another slot
        client._queue.put_nowait(ack)

    client._write.side_effect = answer
    assert await client.start(2) is True
    client._write.side_effect = None
    with patch("custom_components.skyrc_mc3000.client.START_ACK_S", 0.01):
        assert await client.start(2) is False


def test_breakin_keeps_its_charge_end():
    """Break-in has the same program number as storage."""
    params = r.compute_params(r.MODELS["AA"], 1900, "breakin")
    assert params.mode == p.Mode.STORAGE and params.charge_cut_mv == 1650


def test_storage_with_a_test_end_above_it():
    key, chem = r.CHEM_BY_NAME["naion"]
    model = r.BatteryModel(key="x", label="x", family=r.CHEMISTRIES[key].family, chem=chem, default_mah=1600,
                           chemistry=key, test_cut_mv=3400)
    params = r.compute_params(model, 1600, "storage")
    assert params.discharge_cut_mv == params.charge_cut_mv == 3100


async def test_failed_start_command_and_write_error(hass, setup):  # noqa: F811
    """Both are kept, without the text of the exception."""
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    mgr.save_cell("AA01", {})
    await _poll(hass, setup)
    fake.start = AsyncMock(side_effect=RuntimeError("AA:BB:CC:DD:EE:FF"))
    await mgr.start([{"slot": 0, "cell": "AA01"}], "charge")
    failed, text = await _failed(hass, setup)
    assert failed["reason"] == "Startbefehl fehlgeschlagen" and "AA:BB" not in text
    fake.write_profile = AsyncMock(side_effect=RuntimeError("AA:BB:CC:DD:EE:FF"))
    await mgr.start([{"slot": 0, "cell": "AA01"}], "charge")
    failed, text = await _failed(hass, setup)
    assert failed["reason"] == "Programm konnte nicht geschrieben werden" and "AA:BB" not in text


async def test_nizn_start_voltage_is_a_rule(hass, setup):  # noqa: F811
    """1.1 V by default, adjustable, no extra warning (#6)."""
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    model = r.BatteryModel(key="x", label="x", family=r.FAMILY_LI, chem=p.Chem.NIZN, default_mah=1600, chemistry="nizn")
    ask = [r.SlotRequest(0, model="x")]

    def plan(mv, rules=None):
        st = p.SlotStatus(0, p.Chem.NIZN, 0, 0, p.STATUS_STANDBY, 0, mv, 0, 0, 24, None, 0)
        return r.plan_start(ask, "charge", {0: st}, {}, {}, rules)[0]

    with patch.dict(r.MODELS, {"x": model}):
        assert plan(1270).ok and plan(1100).ok and not plan(1099).ok and not plan(1960).ok
        assert plan(1099).reason == ("1099 mV liegt unter der Startspannung von 1100 mV für x, "
                                     "einstellbar unter „Programme & Regeln“")
        assert "below the start voltage of 1100 mV" in load_translator("en").msg(plan(1099).reason)
        assert "passt nicht" in plan(1960).reason
        assert not plan(1270, {"nizn_start_mv": 1300}).ok and plan(700, {"nizn_start_mv": 600}).ok
        params = r.compute_params(model, 1600, "charge").to_dict()
        low = p.SlotStatus(0, p.Chem.NIZN, 0, 0, p.STATUS_CHARGE, 60, 1150, params["charge_ma"], 10, 24, None, 0, 0)
        assert mgr._late_check({"model": "x", "params": params}, low) == (None, True)
        # the rule is about the resting voltage, under load it may drop
        assert [r.start_window(model, {"nizn_start_mv": mv}, running=True)[0] for mv in (1500, 1300, 1100, 500)] == [1100, 1100, 900, 300]
        low.voltage_mv = 880
        assert "passt nicht" in mgr._late_check({"model": "x", "params": params}, low)[0]
        with pytest.raises(ValueError):
            mgr.save_config({"nizn_start_mv": 400}, None)
        # the whole start with a deeply discharged cell
        mgr.save_config({"nizn_start_mv": 1100}, {"chemistries": ["ni", "li", "nizn"]})
        fake.slots[0].voltage_mv = 1150
        await _poll(hass, setup)
        res = (await mgr.start([{"slot": 0, "model": "x"}], "charge"))[0]
        assert res["ok"], res
        await mgr.stop(0)
    # a NiMH cell at that voltage gets no new hint about NiZn
    assert r.CHEMISTRIES["nizn"].voltage_window[0] == 1300
    others = [f["key"] for c in r.chemistries_view() for f in c["fields"] if f["key"].endswith("_start_mv")]
    assert others == ["nizn_start_mv"]
