from zipfile import BadZipFile, ZipFile

import pytest

from custom_components.skyrc_mc3000.migration import snapshot_legacy


def test_snapshot_round_trip(tmp_path):
    main = tmp_path / "skyrc_mc3000.entry"
    curves = tmp_path / "skyrc_mc3000.entry.curves"
    assert snapshot_legacy(main, curves) is None
    main.write_bytes(b'{"data":{"cells":{"AA01":{"ir":[41,42]}}}}')
    first = snapshot_legacy(main, curves)
    with ZipFile(first) as backup:
        assert backup.namelist() == [main.name]
    curves.write_bytes(b'{"data":{"AA01":{"tests":[]}}}')
    second = snapshot_legacy(main, curves)
    assert first != second and first.exists()
    assert snapshot_legacy(main, curves) == second
    original = main.read_bytes(), curves.read_bytes()
    main.write_bytes(b'{"data":{}}')
    assert snapshot_legacy(main, curves) != second
    with ZipFile(second) as backup:
        assert (backup.read(main.name), backup.read(curves.name)) == original


def test_corrupt_backup_is_never_replaced(tmp_path):
    main, curves = tmp_path / "entry", tmp_path / "entry.curves"
    curves.write_bytes(b"{}")
    backup = snapshot_legacy(main, curves)
    backup.write_bytes(b"broken")
    with pytest.raises(BadZipFile):
        snapshot_legacy(main, curves)
    assert backup.read_bytes() == b"broken"
    assert not main.exists() and curves.read_bytes() == b"{}"


def test_failed_snapshot_leaves_originals(tmp_path, monkeypatch):
    main, curves = tmp_path / "entry", tmp_path / "entry.curves"
    main.write_bytes(b"{}")

    def fail(*args):
        raise OSError("disk full")

    monkeypatch.setattr("custom_components.skyrc_mc3000.migration.os.link", fail)
    with pytest.raises(OSError, match="disk full"):
        snapshot_legacy(main, curves)
    assert list(tmp_path.iterdir()) == [main]
    assert main.read_bytes() == b"{}"


def test_prepare_history_checks_data_and_preserves_backup(tmp_path):
    import json
    from custom_components.skyrc_mc3000.migration import prepare_history

    main, curves = tmp_path / "entry", tmp_path / "entry.curves"
    old = {"cells": {"AA01": {"history": [{"ts": 2, "result": "done", "ir": 50}, {"ts": 1}], "ir": [41, 50],
                              "tests": [{"mah": 1234}]}, "AA02": {"history": []}}}
    logs = {"AA01": {"tests": [{"log": [[1, 2]]}]}}
    for path, data in ((main, old), (curves, logs)):
        path.write_text(json.dumps({"data": data}))
    staged = prepare_history(main, curves, old, logs)
    assert staged["cells"]["AA01"] == {**old["cells"]["AA01"], "ir_ts": [None, 2], "history": [{"ts": 1}]}
    assert staged["cells"]["AA02"] == {"history": []}
    assert len(old["cells"]["AA01"]["history"]) == 2
    with ZipFile(next(tmp_path.glob("*.zip"))) as archive:
        assert json.loads(archive.read("entry"))["data"] == old
        assert json.loads(archive.read("entry.curves"))["data"] == logs
    with pytest.raises(ValueError):
        prepare_history(main, curves, old, {})
    assert json.loads(main.read_text())["data"] == old


def test_ir_dates_only_for_successful_matching_measurements():
    from custom_components.skyrc_mc3000.migration import resistance_dates

    success = {"result": "done", "ir": 42, "ts": 123, "action": "test"}
    failed = {"result": "error", "ir": 42, "ts": 124}
    assert resistance_dates({"ir": [42], "history": [success, failed]}) == [123]
    assert resistance_dates({"ir": [41, 42], "history": [success]}) == [None, 123]
    assert resistance_dates({"ir": [41], "history": [success]}) == [None]
    assert resistance_dates({"ir": [41], "tests": [{"ts": 123}]}) == [None]
    assert resistance_dates({"ir": [42, 42], "history": [success, dict(success, ts=140)]}) == [123, 140]


@pytest.mark.parametrize("fail", [False, True])
async def test_switch_and_restore(hass, hass_storage, tmp_path, monkeypatch, fail):
    import json
    from homeassistant.helpers.storage import Store
    from custom_components.skyrc_mc3000.manager import MC3000Manager
    from custom_components.skyrc_mc3000.shared import HUB
    from custom_components.skyrc_mc3000.archive import CurveArchive

    monkeypatch.setattr(Store, "path", property(lambda obj: str(tmp_path / obj.key)))
    manager = MC3000Manager(hass, "migration", lambda cb: None)
    cell = {"model": "AA", "capacity_mah": 2000, "ir": [52], "tests": [
        {"ts": 100, "estimated": True, "mah": 1800}], "cv_tail_min": [20],
        "history": [{"result": "done", "ir": 52, "ts": 100}, {"result": "error", "ts": 101}]}
    old = {"cells": {"AA01": cell}, "sessions": {"0": {"model": "AA", "action": "test", "max_dis": 200}}}
    logs = {"AA01": {"tests": [{"ts": 100, "log": [[10, 1400, 100, 8, 1]]}]}}
    for store, payload in ((manager._old_store, old), (manager._curves_store, logs)):
        await store.async_save(payload)
        (tmp_path / store.key).write_text(json.dumps(hass_storage[store.key]))
    if fail:
        async def broken(*args):
            raise OSError("disk full")
        monkeypatch.setattr(CurveArchive, "write", broken)
    await manager.async_load()
    assert await manager.export_curves() == logs
    assert manager.data["sessions"][0]["max_dis"] == 200
    if fail:
        assert not manager._archive and manager._load_notes == ["failed"]
        assert manager.data["cells"]["AA01"] == cell
        assert hass_storage[manager._store.key]["data"] == old
    else:
        migrated = manager.data["cells"]["AA01"]
        assert migrated == {**cell, "history": cell["history"][-1:], "ir_ts": [100]}
        await manager.flush()
        hass.data.pop(HUB)  # Home Assistant starts again
        again = MC3000Manager(hass, "migration", lambda cb: None)
        original = Store.async_load
        reads = []
        async def track(self):
            reads.append(self.key)
            return await original(self)
        monkeypatch.setattr(Store, "async_load", track)
        await again.async_load()
        assert reads == [manager._store.key, manager._old_store.key]
        assert await again.export_curves() == logs
    with ZipFile(next(tmp_path.glob("*.zip"))) as archive:
        for store, expected in ((manager._old_store, old), (manager._curves_store, logs)):
            hass_storage[store.key] = json.loads(archive.read(store.key))
            assert await Store(hass, 1, store.key).async_load() == expected


async def test_missing_file_and_silent_write_failure(hass, hass_storage, monkeypatch):
    from homeassistant.helpers.storage import Store
    from homeassistant.exceptions import HomeAssistantError
    from custom_components.skyrc_mc3000.archive import CurveArchive
    state = {"pending": {}, "index": {}, "removed": []}
    archive = CurveArchive(hass, "test", state)
    archive.append("A", "charges", {"ts": 10})
    async def ignored(self, data):
        pass
    with monkeypatch.context() as patch:
        patch.setattr(Store, "async_save", ignored)
        with pytest.raises(HomeAssistantError):
            await archive.flush()
    assert state["pending"]
    await archive.flush()
    assert (await archive.export())["A"]["charges"] == [{"ts": 10}]
    await archive.store(state["index"]["A"]).async_remove()
    with pytest.raises(HomeAssistantError):
        await archive.export()


async def test_failed_index_write_preserves_curve(hass, hass_storage, monkeypatch):
    from homeassistant.exceptions import HomeAssistantError
    from custom_components.skyrc_mc3000.manager import MC3000Manager
    manager = MC3000Manager(hass, "checkpoint", lambda cb: None)
    await manager.async_load()
    archive = manager._archive
    archive.append("A", "tests", {"ts": 1})
    await manager.flush()
    token = archive.state["index"]["A"]
    archive.discard("A")

    async def ignored(data):
        pass
    with monkeypatch.context() as patch:
        patch.setattr(manager._store, "async_save", ignored)
        with pytest.raises(HomeAssistantError):
            await archive.flush()
    assert await archive.read(token)
    assert archive.state["removed"] == [token]
    await manager.flush()
    assert archive.store(token).key not in hass_storage


@pytest.mark.parametrize("broken", ["entry", "curves"])
def test_snapshot_precedes_ha_recovery(tmp_path, broken):
    from custom_components.skyrc_mc3000.migration import protect_legacy
    main, curves = tmp_path / "entry", tmp_path / "curves"
    for path in (main, curves):
        path.write_bytes(b"broken" if path.name == broken else b'{"data":{}}')
    with pytest.raises(ValueError):
        protect_legacy(main, curves)
    with ZipFile(next(tmp_path.glob("*.zip"))) as archive:
        assert archive.read(broken) == b"broken"
