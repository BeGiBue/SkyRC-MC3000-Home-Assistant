"""NiZn programs (public issue #6)."""
import json
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.skyrc_mc3000 import protocol as p, rules as r
from custom_components.skyrc_mc3000.client import ChargerNotConnected, MC3000Client
from custom_components.skyrc_mc3000.diagnostics import async_get_config_entry_diagnostics

from .fake_charger import FakeClient
from .test_integration import _custom, _poll, setup  # noqa: F401 (fixtures)


@pytest.mark.parametrize("name", list(r.CHEM_BY_NAME))
def test_keep_voltage(name):
    """The charger can ignore a profile with 0 in this field."""
    key, chem = r.CHEM_BY_NAME[name]
    c = r.CHEMISTRIES[key]
    model = r.BatteryModel(key="x", label="x", family=c.family, chem=chem, default_mah=1600, chemistry=key)
    for action in c.actions:
        raw = p.build_profile(1, r.compute_params(model, 1600, action))
        keep = int.from_bytes(raw[24:26], "big")
        if name == "nizn":
            assert keep == 1200
        else:  # RAM is unchanged, nobody reported a problem with it
            assert keep == 0 if name == "ram" else keep > 0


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
    assert failed["sent"] == fake.written[0].to_dict()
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
