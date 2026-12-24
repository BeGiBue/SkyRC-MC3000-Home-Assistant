"""2.0: one file for all chargers, moved from the files of version 1.x (#9)."""
from copy import deepcopy
import json
from unittest.mock import patch

from homeassistant.helpers.storage import Store
import pytest

from custom_components.skyrc_mc3000 import storage
from custom_components.skyrc_mc3000.archive import CurveArchive
from custom_components.skyrc_mc3000.const import DOMAIN
from custom_components.skyrc_mc3000.manager import MC3000Manager
from custom_components.skyrc_mc3000.shared import HUB

from .test_integration import _custom, setup  # noqa: F401 (fixtures)

SHARED = storage.SHARED_KEY
TYPES = [{"key": "AA", "label": "AA", "chem": "eneloop", "mah": 1900}]


def _cell(note="", **more):
    return {"model": "AA", "capacity_mah": 1900, "nominal_mah": 1900, "note": note, "cycles": 3, "ir": [50], "ir_ts": [10],
            "tests": [{"ts": 10, "mah": 1850}], "history": [{"ts": 10, "action": "test", "result": "done"}], **more}


def _old(cells, index=None, **more):
    """Main file as 1.9.0 writes it."""
    return {
        "single_result": True, "curve_archive": {"index": index or {}, "pending": {}, "removed": []}, "cells": cells,
        "rules": {"temp_cut_c": 44}, "settings": {"notify_targets": ["mobile_app_x"], "plug_switch": "switch.lader",
                                                  "plug_auto_off": True, "emergency_button": False},
        "sessions": {"2": {"cell": next(iter(cells), None), "model": "AA", "action": "charge", "started": 5, "params": {}}},
        "unlabeled_stats": {"since": 1, "counts": {"charge": 2}}, "care": {"later": {"idle:AA01": "2026-12-30"}},
        "reminder_sent": {"test:AA01": 7}, "types": deepcopy(TYPES), "flags": ["measurement_sensors_off"], "plug": {"wh": 5},
        "errors": [{"id": 4, "kind": "error", "text": "Schacht 1: Fehler", "ts": 3}], "error_seq": 9, **more}


def _put(hass_storage, key, data):
    hass_storage[key] = {"version": 1, "minor_version": 1, "key": key, "data": deepcopy(data)}


async def _load(hass, entry="one", beside=False):
    """Like after a restart of Home Assistant; beside: while others are running."""
    if not beside:
        hass.data.pop(HUB, None)
    mgr = MC3000Manager(hass, entry, lambda cb: None)
    await mgr.async_load()
    return mgr


def _curves(hass_storage, prefix, token, value):
    _put(hass_storage, f"{prefix}.archive/{token}", {"tests": [{"ts": value, "log": []}]})


async def test_move_keeps_everything(hass, hass_storage):
    token = "a" * 32
    old = _old({"AA01": _cell("eins"), "AA02": _cell("zwei")}, {"AA01": token},
               damaged={"cells": {"ZZ01": {"model": "ZZ", "aside_type": None}}}, override_backup={"ts": 1, "cells": {}})
    _put(hass_storage, f"{DOMAIN}.one", old)
    _curves(hass_storage, f"{DOMAIN}.one", token, 10)
    before = {k: deepcopy(v) for k, v in hass_storage.items()}
    mgr = await _load(hass)
    assert mgr._store.key == SHARED and not mgr._load_notes
    file = hass_storage[SHARED]["data"]
    assert file["devices"]["one"]["errors"] == old["errors"] and file["devices"]["one"]["error_seq"] == 9
    assert file["devices"]["one"]["settings"] == {"plug_switch": "switch.lader", "plug_auto_off": True}
    assert "plug_switch" not in file["settings"] and "sessions" not in file and "errors" not in file
    # the working data is what 1.9 would have loaded
    assert mgr.data["cells"] == old["cells"] and list(mgr.data["sessions"]) == [2]
    for key in ("care", "reminder_sent", "plug", "flags", "unlabeled_stats", "errors", "error_seq", "damaged"):
        assert mgr.data[key] == old[key], key
    assert mgr.data["rules"]["temp_cut_c"] == 44
    settings = mgr.data["settings"]
    assert settings["plug_switch"] == "switch.lader" and settings["emergency_button"] is False
    assert await mgr.export_curves() == {"AA01": {"tests": [{"ts": 10, "log": []}]}}
    # the old files are untouched: the way back to 1.9
    assert {k: hass_storage[k] for k in before} == before
    # changes go to the common file only and survive a restart
    mgr.data["cells"]["AA01"]["note"] = "neu"
    mgr._archive.append("AA02", "tests", {"ts": 20, "log": []})
    await mgr.flush()
    assert {k: hass_storage[k] for k in before} == before
    again = await _load(hass)
    assert again.data["cells"]["AA01"]["note"] == "neu" and set(await again.export_curves()) == {"AA01", "AA02"}
    assert again.data["sessions"] == mgr.data["sessions"]


@pytest.mark.parametrize("where", ["curve", "file"])
async def test_failed_move_goes_on_with_the_old_file(hass, hass_storage, where):
    token = "a" * 32
    old = _old({"AA01": _cell()}, {"AA01": token})
    _put(hass_storage, f"{DOMAIN}.one", old)
    _curves(hass_storage, f"{DOMAIN}.one", token, 10)
    save = Store.async_save

    async def broken(self, data):
        if self.key.startswith(f"{SHARED}.archive" if where == "curve" else SHARED) and (where == "curve" or "archive" not in self.key):
            return None  # Home Assistant only logs a full disk
        return await save(self, data)

    with patch.object(Store, "async_save", broken):
        mgr = await _load(hass)
    assert SHARED not in hass_storage and mgr._load_notes == ["failed"] and mgr._store.key == f"{DOMAIN}.one"
    mgr.data["cells"]["AA01"]["note"] = "weiter"
    await mgr.flush()
    assert hass_storage[f"{DOMAIN}.one"]["data"]["cells"]["AA01"]["note"] == "weiter"
    assert hass_storage[f"{DOMAIN}.one"]["data"]["errors"] and "devices" not in hass_storage[f"{DOMAIN}.one"]["data"]
    # next start: moved, with the changes made meanwhile
    mgr = await _load(hass)
    assert mgr._store.key == SHARED and mgr.data["cells"]["AA01"]["note"] == "weiter" and not mgr._load_notes


async def test_older_version_used_in_between(hass, hass_storage):
    token = "a" * 32
    old = _old({"AA01": _cell("alt")}, {"AA01": token})
    _put(hass_storage, f"{DOMAIN}.one", old)
    _curves(hass_storage, f"{DOMAIN}.one", token, 10)
    mgr = await _load(hass)
    mgr._archive.append("AA01", "tests", {"ts": 20, "log": []})
    mgr.data["cells"]["AA01"]["note"] = "aus 2.0"
    await mgr.flush()
    # back to 1.9 without a change: the data of 2.0 stays
    # nor does what 1.9 saves every day by itself
    hass_storage[f"{DOMAIN}.one"]["data"].update(care={"last": "2026-12-24"}, reminder_sent={}, errors=[], sessions={})
    assert (await _load(hass)).data["cells"]["AA01"]["note"] == "aus 2.0"
    hass_storage[f"{DOMAIN}.one"]["data"]["cells"]["AA01"]["note"] = "aus 1.9"
    mgr = await _load(hass)
    assert mgr.data["cells"]["AA01"]["note"] == "aus 1.9" and mgr._load_notes == ["again"]
    for part in ("types", "rules", "settings"):
        base = hass_storage[f"{DOMAIN}.one"]["data"]
        assert storage.fingerprint(base) != storage.fingerprint({**base, part: None}), part
    kept = [v["data"] for k, v in hass_storage.items() if k.startswith(SHARED + ".") and "archive" not in k]
    assert len(kept) == 1 and kept[0]["cells"]["AA01"]["note"] == "aus 2.0"
    # the backup is complete, with the curves recorded by 2.0
    saved = CurveArchive(hass, SHARED, kept[0]["curve_archive"])
    assert [t["ts"] for t in (await saved.export())["AA01"]["tests"]] == [10, 20]
    assert [t["ts"] for t in (await mgr.export_curves())["AA01"]["tests"]] == [10]
    assert (await _load(hass))._load_notes == []


async def test_second_old_charger_is_merged(hass, hass_storage):
    a, b, c = "a" * 32, "b" * 32, "c" * 32
    _put(hass_storage, f"{DOMAIN}.one", _old({"AA01": _cell("erster")}, {"AA01": a}))
    _curves(hass_storage, f"{DOMAIN}.one", a, 1)
    await _load(hass)
    second = _old({"AA01": _cell("zweiter"), "AA05": _cell("frei"), "XX01": _cell(model="XX"), "YY01": _cell(model="YY")},
                  {"AA01": b, "AA05": c}, damaged={"cells": {"AA01": {"model": "WEG"}}})
    second["types"] = [*TYPES, {"key": "XX", "label": "X", "chem": "liion", "mah": 3000}]
    second["rules"], second["settings"]["plug_switch"] = {"temp_cut_c": 40}, "switch.zwei"
    _put(hass_storage, f"{DOMAIN}.two", second)
    for token in (b, c):
        _curves(hass_storage, f"{DOMAIN}.two", token, 2)
    mgr = await _load(hass, "two")
    cells = mgr.data["cells"]
    assert cells["AA01"]["note"] == "erster" and cells["AA05"]["note"] == "frei" and "XX01" in cells
    aside = mgr.data["damaged"]["cells"]
    assert mgr.data["unlabeled_stats"]["counts"] == {"charge": 4} and mgr.data["care"]["later"] == {"idle:AA01": "2026-12-30"}
    assert {v.get("note", v["model"]) for k, v in aside.items() if k.startswith("AA01")} == {"zweiter", "WEG"} and "YY01" in aside
    assert {u["code"] for u in mgr.damaged_view()["unfit"]} == {"AA01", "YY01"}  # types not known any more
    assert mgr.damaged_view()["reused"] == ["AA01"]
    assert set(await mgr.export_curves()) == {"AA01", "AA05"}
    assert mgr.data["rules"]["temp_cut_c"] == 44  # the common rules win
    assert mgr.data["settings"]["plug_switch"] == "switch.zwei"  # each charger keeps its plug
    await mgr.flush()
    first = await _load(hass, "one")
    assert first.data["settings"]["plug_switch"] == "switch.lader" and "AA05" in first.data["cells"]
    assert set(hass_storage[SHARED]["data"]["devices"]) == {"one", "two"}


@pytest.mark.parametrize("other,label", [({"chem": "lifepo4"}, "x"), ({"max_ma": 1000}, "x"), ({"test_cut_mv": 3000}, "x"),
                                         ({"programs": {"charge": {"std": True}}}, "x"), ({}, "anderer Name")])
async def test_same_prefix_that_charges_differently_stays_aside(hass, hass_storage, other, label):
    """Never charge a cell with the chemistry or current of a namesake."""
    kind = {"key": "18", "label": "18650", "chem": "liion", "mah": 3000, "max_ma": 1500}
    first, second = _old({"18-01": _cell(model="18")}), _old({"18-05": _cell("fremd", model="18"), "18-01": _cell(model="18")})
    first["types"], second["types"] = [kind], [{**kind, "label": label, "mah": 2500, **other}]
    _put(hass_storage, f"{DOMAIN}.one", first)
    _put(hass_storage, f"{DOMAIN}.two", second)
    await _load(hass)
    for _ in range(3):  # and it does not slip back at a later start
        mgr = await _load(hass, "two")
        await mgr.flush()
        assert ("18-05" in mgr.data["cells"]) is not bool(other)
        view = mgr.damaged_view()
        assert sorted(u["code"] for u in view["unfit"]) == (["18-01", "18-05"] if other else [])
        assert view["cells"] == [] and view["reused"] == ([] if other else ["18-01"])  # no advice that does not help
    if other:
        # not even after the number became free
        mgr.data["cells"].pop("18-01")
        await mgr.flush()
        mgr = await _load(hass, "two")
        assert "18-01" not in mgr.data["cells"] and len(mgr.damaged_view()["unfit"]) == 2
        assert mgr.damaged_view()["unfit"][0]["max_ma"] == other.get("max_ma", 1500) and mgr.damaged_view()["unfit"][0]["chem"]
        # back once the type matches
        mgr.data["types"][0].update(second["types"][0])
        await mgr.flush()
        mgr = await _load(hass, "two")
        assert mgr.data["cells"]["18-05"]["note"] == "fremd" and "aside_type" not in mgr.data["cells"]["18-05"]
        assert not mgr.damaged_view()["unfit"]


async def test_unknown_type_of_the_other_charger_never_guessed(hass, hass_storage):
    """Its type was damaged or deleted: only the common namesake is left."""
    kind = {"key": "18", "label": "18650", "chem": "liion", "mah": 3000, "max_ma": 1500}
    first = _old({"18-01": _cell(model="18")})
    second = _old({"18-05": _cell(model="18")}, damaged={"cells": {"18-06": _cell(model="18")}, "types": {"18": {"key": "18"}}})
    first["types"], second["types"] = [kind], [{**kind, "chem": "kaputt"}, *TYPES]
    _put(hass_storage, f"{DOMAIN}.one", first)
    _put(hass_storage, f"{DOMAIN}.two", second)
    await _load(hass)
    for _ in range(3):
        mgr = await _load(hass, "two")
        await mgr.flush()
        assert set(mgr.data["cells"]) == {"18-01"}
        assert {(u["code"], u["chem"]) for u in mgr.damaged_view()["unfit"]} == {("18-05", None), ("18-06", None)}


async def test_type_of_the_second_charger_revives_nothing(hass, hass_storage):
    """The first charger's own type was damaged, its battery waits set aside."""
    kind = {"key": "18", "label": "18650", "chem": "liion", "mah": 3000, "max_ma": 1500}
    _put(hass_storage, f"{DOMAIN}.one", _old({"18-05": _cell(model="18"), "AA01": _cell()}))  # LiFePO4 once, type lost
    second = _old({"18-07": _cell(model="18")})
    second["types"] = [kind]
    _put(hass_storage, f"{DOMAIN}.two", second)
    first = await _load(hass)
    assert [u["code"] for u in first.damaged_view()["unfit"]] == ["18-05"] and not first._load_notes
    await first.flush()
    for notes in (["merged"], [], []):
        mgr = await _load(hass, "two")
        await mgr.flush()
        assert set(mgr.data["cells"]) == {"AA01", "18-07"} and mgr._load_notes == notes
        assert [u["code"] for u in mgr.damaged_view()["unfit"]] == ["18-05"]


def test_wrap_and_unwrap_are_opposites():
    data = {**_old({"AA01": _cell()}), "sessions": {1: {"a": 1}}}
    others = {"devices": {"x": {"errors": []}}, "moved": {"x": "1"}}
    file = json.loads(json.dumps(storage.wrap(data, "one", others)))
    back, rest = storage.unwrap(file, "one")
    assert back == {**data, "sessions": {"1": {"a": 1}}} and rest == others
    # a new charger starts with the common data only
    fresh, rest = storage.unwrap(file, "new")
    assert "sessions" not in fresh and "plug_switch" not in fresh["settings"] and set(rest["devices"]) == {"x", "one"}


@pytest.mark.parametrize("name", [SHARED, f"{DOMAIN}.one"])
async def test_damaged_file_stops_instead_of_starting_empty(hass, hass_storage, tmp_path, monkeypatch, name):
    monkeypatch.setattr(Store, "path", property(lambda obj: str(tmp_path / obj.key)))
    (tmp_path / name).write_text('{"data": {"cells"')
    with pytest.raises(ValueError):
        await _load(hass)
    assert (tmp_path / name).exists() and SHARED not in hass_storage


async def test_damaged_old_file_after_the_move_is_ignored(hass, hass_storage, tmp_path, monkeypatch):
    monkeypatch.setattr(Store, "path", property(lambda obj: str(tmp_path / obj.key)))
    _put(hass_storage, f"{DOMAIN}.one", _old({"AA01": _cell("da")}))
    await _load(hass)
    (tmp_path / f"{DOMAIN}.one").write_text("kaputt")
    assert (await _load(hass)).data["cells"]["AA01"]["note"] == "da"


async def test_damaged_data_is_reported_at_the_entry(hass, setup):
    from homeassistant.config_entries import ConfigEntryState

    assert await hass.config_entries.async_unload(setup.entry_id)
    with patch.object(MC3000Manager, "async_load", side_effect=json.JSONDecodeError("x", "", 0)):
        await hass.config_entries.async_setup(setup.entry_id)
    assert setup.state is ConfigEntryState.SETUP_ERROR and setup.error_reason_translation_key == "damaged_data"
    assert await hass.config_entries.async_reload(setup.entry_id)


async def test_remove_and_set_up_again(hass, setup, hass_storage):
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    setup.runtime_data.save_cell("AA01", {"note": "bleibt"})
    setup.runtime_data.data["settings"]["plug_switch"] = "switch.alt"
    assert await hass.config_entries.async_remove(setup.entry_id)
    await hass.async_block_till_done()
    assert not hass_storage[SHARED]["data"]["devices"]
    entry = MockConfigEntry(domain=DOMAIN, title="neu", data={"address": "AA:BB:CC:DD:EE:00"}, unique_id="AA:BB:CC:DD:EE:00")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    mgr = entry.runtime_data
    assert mgr.data["cells"]["AA01"]["note"] == "bleibt" and not mgr.data["settings"]["plug_switch"]
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_older_version_never_drops_batteries_of_the_other_charger(hass, hass_storage):
    _put(hass_storage, f"{DOMAIN}.one", _old({"AA01": _cell()}))
    _put(hass_storage, f"{DOMAIN}.two", _old({"AA05": _cell()}))
    await _load(hass)
    await _load(hass, "two")
    hass_storage[f"{DOMAIN}.one"]["data"]["cells"]["AA01"]["note"] = "aus 1.9"
    mgr = await _load(hass)
    assert set(mgr.data["cells"]) == {"AA01", "AA05"} and mgr._load_notes == ["kept"]
    await mgr.flush()
    assert (await _load(hass))._load_notes == []  # told once


async def test_missing_common_file_is_noticed(hass, hass_storage):
    _put(hass_storage, f"{DOMAIN}.one", _old({"AA01": _cell()}))
    await _load(hass)  # noticed from the first start on
    hass_storage.pop(SHARED)
    with pytest.raises(ValueError):
        await _load(hass)
    assert SHARED not in hass_storage


async def test_new_installation_starts_twice_without_data(hass, hass_storage):
    await _load(hass)
    assert not (await _load(hass)).data["cells"]


async def test_removing_a_charger_whose_move_failed_keeps_its_batteries(hass, setup, hass_storage):
    assert await hass.config_entries.async_unload(setup.entry_id)
    for key in [k for k in hass_storage if k.startswith(SHARED)]:
        hass_storage.pop(key)
    _put(hass_storage, f"{DOMAIN}.{setup.entry_id}", _old({"AA01": _cell("bleibt")}))
    assert await hass.config_entries.async_remove(setup.entry_id)
    mgr = await _load(hass, "neu")
    assert mgr.data["cells"]["AA01"]["note"] == "bleibt" and not mgr.data["errors"]


async def test_removing_an_unused_second_entry(hass, setup, hass_storage):
    """Its batteries stay (decision 23.12.2026), taken over by the running charger."""
    from homeassistant.config_entries import ConfigEntryDisabler
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    setup.runtime_data.save_cell("AA01", {"note": "da"})
    entry = MockConfigEntry(domain=DOMAIN, data={"address": "AA:BB:CC:DD:EE:01"}, disabled_by=ConfigEntryDisabler.USER)
    entry.add_to_hass(hass)
    _put(hass_storage, f"{DOMAIN}.{entry.entry_id}", _old({"AA05": _cell()}))
    assert await hass.config_entries.async_remove(entry.entry_id)
    assert await hass.config_entries.async_reload(setup.entry_id)
    assert set(setup.runtime_data.data["cells"]) == {"AA01", "AA05"}
    assert f"{DOMAIN}.{entry.entry_id}" in hass_storage  # not lost either


@pytest.mark.parametrize("why", ["missing", "disk", "k3"])
async def test_removing_tells_if_batteries_cannot_be_kept(hass, setup, hass_storage, why):
    from homeassistant.components import persistent_notification as pn

    assert await hass.config_entries.async_unload(setup.entry_id)
    for key in [k for k in hass_storage if k.startswith(SHARED)]:
        hass_storage.pop(key)
    old = _old({"AA01": _cell()})
    if why == "k3":
        old.pop("curve_archive")
    _put(hass_storage, f"{DOMAIN}.{setup.entry_id}", old)
    if why == "missing":
        _put(hass_storage, storage.MARK_KEY, {"since": 1})

    async def full(self, data):
        return None

    with patch.object(Store, "async_save", full if why == "disk" else Store.async_save):
        assert await hass.config_entries.async_remove(setup.entry_id)
    await hass.async_block_till_done()
    assert f"{DOMAIN}_storage_removed" in pn._async_get_or_create_notifications(hass)
    assert SHARED not in hass_storage and hass_storage[f"{DOMAIN}.{setup.entry_id}"]["data"] == old


@pytest.mark.parametrize("note", ["again", "kept", "merged", "failed"])
async def test_notes_reach_the_bell(hass, setup, note):
    from homeassistant.components import persistent_notification as pn

    mgr = setup.runtime_data
    mgr._load_notes = [note]
    mgr._tell_load_notes()
    shown = pn._async_get_or_create_notifications(hass)[f"{DOMAIN}_storage_{note}"]
    assert shown["message"] and not mgr._load_notes


async def test_unwritable_mark_does_not_undo_the_move(hass, hass_storage):
    _put(hass_storage, f"{DOMAIN}.one", _old({"AA01": _cell()}))
    save = Store.async_save

    async def broken(self, data):
        if self.key == storage.MARK_KEY:
            raise OSError("disk full")
        await save(self, data)

    with patch.object(Store, "async_save", broken):
        mgr = await _load(hass)
    assert mgr.uses_shared_storage and not mgr._load_notes


async def test_known_chemistry_of_a_set_aside_battery_decides(hass, hass_storage):
    """Type damaged at the first charger, but its chemistry is readable."""
    kind = {"key": "18", "label": "18650", "chem": "lifepo4", "mah": 1500}
    first = _old({"AA01": _cell()}, damaged={"cells": {"18-05": _cell(model="18")}, "types": {"0": {**kind, "mah": "x"}}})
    for chem, back in (("liion", False), ("lifepo4", True)):
        hass_storage.clear()
        _put(hass_storage, f"{DOMAIN}.one", first)
        second = _old({})
        second["types"] = [{**kind, "chem": chem}]
        _put(hass_storage, f"{DOMAIN}.two", second)
        await _load(hass)
        assert ("18-05" in (await _load(hass, "two")).data["cells"]) is back


async def test_note_of_an_earlier_set_aside_battery_wins(hass, hass_storage):
    """Second charger: LiFePO4 type damaged, prefix created again as Li-Ion."""
    kind = {"key": "18", "label": "18650", "chem": "liion", "mah": 1500}
    second = _old({}, damaged={"cells": {"18-05": _cell(model="18")}, "types": {"0": {**kind, "chem": "lifepo4", "mah": "x"}}})
    second["types"] = [kind]
    _put(hass_storage, f"{DOMAIN}.one", _old({"AA01": _cell()}))
    _put(hass_storage, f"{DOMAIN}.two", second)
    await _load(hass)
    for _ in range(3):
        mgr = await _load(hass, "two")
        await mgr.flush()
        assert "18-05" not in mgr.data["cells"]
        assert [(u["code"], u["chem"]) for u in mgr.damaged_view()["unfit"]] == [("18-05", "LiFePO4")]


async def test_earlier_set_aside_battery_keeps_its_current_limit(hass, hass_storage):
    """Same chemistry, but the common type of that name allows more current."""
    kind = {"key": "18", "label": "18650", "chem": "lifepo4", "mah": 1500, "max_ma": 1000}
    second = _old({}, damaged={"cells": {"18-05": _cell(model="18")}, "types": {"0": {**kind, "mah": "x"}}})
    second["types"] = [kind]
    first = _old({"AA01": _cell()})
    first["types"] = [*first.get("types", []), {**kind, "max_ma": 3000}]
    _put(hass_storage, f"{DOMAIN}.one", first)
    _put(hass_storage, f"{DOMAIN}.two", second)
    await _load(hass)
    mgr = await _load(hass, "two")
    assert "18-05" not in mgr.data["cells"]
    assert [(u["code"], u["max_ma"]) for u in mgr.damaged_view()["unfit"]] == [("18-05", 1000)]


def test_old_note_on_a_battery_in_use_is_dropped():
    """2.0 to 1.x and back: the type used last counts, not an earlier note."""
    kind = {"key": "18", "label": "18650", "chem": "liion", "mah": 1500}
    old = _old({"18-05": {**_cell(model="18"), "aside_type": {"chem": "lifepo4"}}})
    old["types"] = [kind]
    shared = _old({"18-05": _cell(model="18")})
    shared["types"] = [kind]
    out, _taken = storage.merge(shared, old)
    assert [c["aside_type"]["chem"] for c in out["damaged"]["cells"].values()] == ["liion"]
