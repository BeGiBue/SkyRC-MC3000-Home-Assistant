"""Functions of 1.8.0: hideable emergency button, voltage warning, pending stops, mute slots."""
import time
from unittest.mock import patch

import pytest

from custom_components.skyrc_mc3000 import i18n
from custom_components.skyrc_mc3000 import protocol as p
from custom_components.skyrc_mc3000 import rules as r

from .fake_charger import FakeClient
from .test_fixes_172 import _wait_for
from .test_integration import _custom, _poll, _restart, setup  # noqa: F401 (fixtures)


async def test_emergency_button_setting(hass, setup):
    mgr = setup.runtime_data
    hass.states.async_set("switch.lader", "on")
    mgr.save_config(None, {"plug_switch": "switch.lader"})
    assert mgr.state()["emergency_button"] is True
    mgr.save_config(None, {"emergency_button": False})
    assert mgr.state()["emergency_button"] is False
    # hidden, not disabled: the function itself keeps working
    assert mgr.state()["plug"]["switch"] == "switch.lader"
    with pytest.raises(ValueError):
        mgr.save_config(None, {"emergency_button": "no"})


async def test_overlap_warning_only_off_for_numbered(hass, setup):
    mgr = setup.runtime_data
    mgr.save_config(None, {"chemistries": ["ni", "nizn"]})
    mgr.save_cell("AA01", {})
    await _poll(hass, setup)
    mgr.statuses[0].voltage_mv = 1400

    def warned(**req):
        return any("passt auch zu" in w for w in mgr.plan([{"slot": 0, **req}], "charge")[0].warnings)

    assert warned(cell="AA01") and warned(model="AA")
    mgr.save_config(None, {"overlap_warning": False})
    assert not warned(cell="AA01") and warned(model="AA")


async def _pending(hass, setup):
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    await _poll(hass, setup)
    mgr.save_cell("AA01", {})
    await mgr.start([{"slot": 0, "cell": "AA01"}], "charge")
    await _poll(hass, setup)
    real = fake.stop

    async def gone(mask):
        raise TimeoutError

    fake.stop = gone
    with pytest.raises(Exception, match="versucht es weiter"):
        await mgr.stop(0)
    fake.stop = real
    return mgr, fake


async def test_pending_stop_is_shown_and_reported(hass, setup):
    mgr, fake = await _pending(hass, setup)
    assert mgr.state()["slots"][0]["session"]["stopping"] is True
    await _wait_for(hass, mgr, lambda: 0 not in mgr.data["sessions"])
    assert not fake.slots[0].is_working
    assert mgr.banners[-1]["text"] == "Schacht 1 (AA01): Vorgemerkter Stopp ausgeführt."
    assert mgr.data["cells"]["AA01"]["history"][-1]["result"] == "stopped"


async def test_mute_slot_is_reported_once(hass, setup):
    mgr = setup.runtime_data
    await _poll(hass, setup)
    mgr.data["sessions"][1] = {"cell": "AA02", "model": "AA", "action": "charge", "started": 1, "params": {}}
    mgr.last_connected_at = 1
    mgr._slot_seen[1] = time.time() - 300
    mgr._check_mute_slots()
    mgr._check_mute_slots()
    texts = [b["text"] for b in mgr.data["errors"]]
    assert len(texts) == 1 and texts[0].startswith("Schacht 2 (AA02) antwortet seit 5 min nicht.")
    en = i18n.load_translator("en")
    assert en.msg(texts[0]).startswith("Slot 2 (AA02) has not answered for 5 min.")
    # an answer arms it again
    mgr._slot_seen[1] = time.time()
    mgr._mute_sent.clear()
    mgr._check_mute_slots()
    assert len(mgr.data["errors"]) == 1


async def test_batteries_return_with_their_type(hass, setup):
    mgr = setup.runtime_data
    mgr.data["damaged"] = {"cells": {"AA07": {"model": "AA", "capacity_mah": 2000}, "ZZ01": {"model": "ZZ"}},
                           "types": {"0": {"key": "AA", "chem": "eneloop"}, "1": {"key": "ZZ", "chem": "lifepo4", "mah": "x"}}}
    await _restart(hass, setup)
    mgr = setup.runtime_data
    assert "AA07" in mgr.data["cells"] and mgr.damaged_view() == {
        "cells": [{"code": "ZZ01", "chem": "LiFePO4"}], "unfit": [], "reused": [], "types": ["ZZ"]}
    # created anew before the restart: neither entry overwrites the other
    old = {"model": "AA", "capacity_mah": 1500, "note": "alt", "tests": [{"ts": 5, "mah": 1500}]}
    mgr.data["damaged"]["cells"]["AA08"] = dict(old)
    mgr.data["damaged"]["types"] = {"0": {"key": "AA", "label": "x", "chem": "eneloop"}, "1": {"key": "QQ"}}
    mgr.save_cell("AA08", {"note": "neu"})
    for _ in range(2):
        await _restart(hass, setup)
        mgr = setup.runtime_data
        assert mgr.data["cells"]["AA08"]["note"] == "neu" and mgr.data["damaged"]["cells"]["AA08"] == {
            **old, "aside_type": {"chem": "eneloop"}}
    assert mgr.damaged_view() == {"cells": [{"code": "ZZ01", "chem": "LiFePO4"}], "unfit": [], "reused": ["AA08"], "types": ["QQ"]}


async def test_state_names_recipients(hass, setup):
    mgr = setup.runtime_data
    assert mgr.state()["notify"] is False
    mgr.data["settings"]["notify_targets"] = ["mobile_app_x"]
    assert mgr.state()["notify"] is True


async def test_panel_title_follows_the_system_language(hass):
    for language, title in (("de", "SkyRC Ladegerät"), ("de-CH", "SkyRC Ladegerät"), ("en", "SkyRC Charger"), ("fr", "SkyRC Charger")):
        with patch.object(hass.config, "language", language):
            assert i18n.panel_title(hass) == title


@pytest.mark.parametrize("wrong", [137, p.STATUS_DONE])
@pytest.mark.parametrize("times", [1, 3, 99])
async def test_wrong_reading_never_cancels_a_pending_stop(hass, setup, wrong, times):
    """Whatever the slot reports, the stop is sent and the run counts as stopped."""
    mgr, fake = await _pending(hass, setup)
    real, stops, left = fake.get_status, [], [times]
    stop = fake.stop

    async def status(slot):
        st = await real(slot)
        if slot == 0 and left[0] > 0 and st.is_working:
            left[0] -= 1
            st.status = wrong
        return st

    async def counted(mask):
        stops.append(mask)
        await stop(mask)

    fake.get_status, fake.stop = status, counted
    await _wait_for(hass, mgr, lambda: 0 not in mgr.data["sessions"])
    assert stops and not fake.slots[0].is_working
    cell = mgr.data["cells"]["AA01"]
    assert cell["history"][-1]["result"] == "stopped" and not cell.get("cycles")


async def test_loop_notes_signal_and_answers(hass, setup):
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    mgr._slot_seen.clear()
    mgr.last_signal = None
    mgr.read_signal = lambda: {"rssi_dbm": -61, "time": 1}
    fake.connected = False
    await _wait_for(hass, mgr, lambda: len(mgr._slot_seen) == 4)
    assert mgr.last_signal["rssi_dbm"] == -61
    assert time.time() - mgr._slot_seen[1] < 60


async def test_poll_loop_reports_mute_slot_and_survives(hass, setup):
    """Through the real loop, with a run whose battery type is gone."""
    mgr, fake = setup.runtime_data, FakeClient.instances[-1]
    await _poll(hass, setup)
    real = fake.get_status

    async def mute(slot):
        if slot == 1:
            raise TimeoutError
        return await real(slot)

    fake.get_status = mute
    mgr.data["sessions"][1] = {"cell": None, "model": "WEG", "action": "charge", "started": 1, "params": {}}
    mgr.last_connected_at = 1
    mgr._slot_seen[1] = time.time() - 300
    await _wait_for(hass, mgr, lambda: mgr.data["errors"])
    assert mgr.data["errors"][0]["text"].startswith("Schacht 2 (WEG) antwortet")
    fake.get_status = real
    with patch.object(mgr, "_check_lost", side_effect=KeyError("x")):
        seen = mgr.poll_seq
        await _wait_for(hass, mgr, lambda: mgr.poll_seq > seen + 1)
    assert 1 not in mgr._mute_sent  # an answer arms the notice again


async def test_no_mute_notice_without_reason(hass, setup):
    mgr = setup.runtime_data
    await _poll(hass, setup)
    now = time.time()
    run = {"cell": "AA02", "model": "AA", "action": "charge", "started": 1, "params": {}}
    mgr.data["sessions"][1] = run
    for started, connected, seen in ((now, 1, 0), (1, now, 0), (1, 1, now)):
        run["started"], mgr.last_connected_at = started, connected
        mgr._slot_seen[1] = seen
        mgr._check_mute_slots()
    mgr._slot_seen[1], mgr.last_connected_at, run["started"] = 0, 1, 1
    with patch.object(type(mgr.plug), "is_off", True):
        mgr._check_mute_slots()
    mgr._silent = 99
    mgr._check_mute_slots()
    assert not mgr.data["errors"]


async def test_signal_keeps_the_time_of_reception(hass):
    from types import SimpleNamespace
    from homeassistant.components import bluetooth
    from custom_components.skyrc_mc3000.diagnostics import read_signal

    info = SimpleNamespace(source="x", rssi=-70, time=time.monotonic() - 600)
    with patch.object(bluetooth, "async_last_service_info", return_value=info), \
         patch.object(bluetooth, "async_scanner_by_source", return_value=None):
        signal = read_signal(hass, "AA:BB:CC:DD:EE:FF")
    assert signal["rssi_dbm"] == -70 and abs(time.time() - 600 - signal["time"]) < 5


async def test_same_number_set_aside_twice_keeps_both(hass, setup):
    """Old AA08 set aside, a new AA08 fails later too: neither may vanish."""
    mgr = setup.runtime_data
    old, new = {"model": "WEG", "note": "alt"}, {"model": "WEG", "note": "neu"}
    mgr.data["damaged"] = {"cells": {"AA08": old}, "types": {"0": {"key": "WEG", "chem": "eneloop"}}}
    mgr.data["cells"]["AA08"] = new
    for _ in range(3):  # stable over restarts
        await mgr._store.async_save(mgr._payload())
        await mgr.async_load()
        kept = mgr.data["damaged"]["cells"]
        assert [c["note"] for c in kept.values()] == ["neu", "alt"] and "AA08" not in mgr.data["cells"]
        assert [c["code"] for c in mgr.damaged_view()["cells"]] == ["AA08"]
    assert list(kept) == ["AA08", "AA08#2"]  # no "AA08#2#2" after several restarts
    # once the type is back the newer entry is used, the older one is kept
    for c in kept.values():
        c["model"] = "AA"
    await mgr._store.async_save(mgr._payload())
    await mgr.async_load()
    assert mgr.data["cells"]["AA08"]["note"] == "neu"
    assert [c["note"] for c in mgr.data["damaged"]["cells"].values()] == ["alt"]
    assert mgr.damaged_view()["reused"] == ["AA08"]
    assert list(mgr.data["damaged"]["cells"]) == ["AA08"]  # its own number again, so it can return


@pytest.mark.parametrize("broken,again,back", [
    ({"chem": "lifepo4", "mah": "x"}, "lifepo4", True), ({"chem": "lifepo4", "mah": "x"}, "liion", False),
    ({"chem": "kaputt"}, "liion", False), ({}, "liion", False), (None, "liion", False)])
async def test_battery_returns_only_with_its_own_chemistry(hass, setup, broken, again, back):
    """Created again as Li-Ion, a LiFePO4 cell would be charged to 4.2 V (#100)."""
    mgr = setup.runtime_data
    mgr.data["cells"]["LF01"] = {"model": "LF", "capacity_mah": 1500, "note": "alt"}
    if broken is not None:
        mgr.data["types"].append({"key": "LF", "label": "x", **broken})
    await _restart(hass, setup)
    mgr = setup.runtime_data
    assert "LF01" not in mgr.data["cells"]
    mgr.data["types"].append({"key": "LF", "label": "neu", "chem": again, "mah": 1500})
    for _ in range(3):
        await _restart(hass, setup)
        mgr = setup.runtime_data
        assert ("LF01" in mgr.data["cells"]) is back
        assert [u["code"] for u in mgr.damaged_view()["unfit"]] == ([] if back else ["LF01"])


async def test_finished_slot_keeps_its_battery_until_taken_out(hass, setup):
    mgr = setup.runtime_data
    sess = {"cell": "AA01", "model": "AA", "action": "discharge", "params": {}, "seen_working": True,
            "started": time.time() - 600, "last_seen": time.time(), "last_status": p.STATUS_DISCHARGE}

    def read(status):
        st = p.SlotStatus(slot=0, status=status, chem=6, mode=3, count=0, time_s=780, voltage_mv=1140, current_ma=0,
                          capacity_mah=113, temp_c=22, ir_mohm=40, led=0)
        mgr.statuses[0] = st
        mgr._track(0, None, st)
        return mgr.state()["slots"][0]

    for end in (p.STATUS_DONE, 130):  # 130: an error of the charger
        mgr.data["sessions"][0] = dict(sess)
        assert read(p.STATUS_DISCHARGE)["last"] is None  # still running
        slot = read(end)
        assert slot["session"] is None
        assert slot["last"] == {"cell": "AA01", "model_label": r.MODELS["AA"].label, "action_label": "Entladen"}
        assert read(end)["last"]
        assert read(p.STATUS_STANDBY)["last"] is None  # taken out or a new one put in
        assert read(p.STATUS_DONE)["last"] is None
