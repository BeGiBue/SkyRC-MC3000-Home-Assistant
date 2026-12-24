"""One store for all chargers (2.0, #9).

Up to 1.9 every charger had a file of its own with batteries, rules, running
sessions and everything else. Now there is one file: what belongs to all
chargers at the top level, what belongs to one charger below "devices". A
single file keeps a finished run and its result together in one write.

The old file and its curves are only read, never changed. They are the way
back: an older version finds them as they were on the day of the move.
"""

from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import logging
from pathlib import Path
import time
from typing import Any
from uuid import uuid4

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store

from . import clean, rules as r
from .archive import CurveArchive
from .const import DOMAIN, STORAGE_VERSION

_LOGGER = logging.getLogger(__name__)

SHARED_KEY = f"{DOMAIN}.shared"
# Written once the common file exists. If that file is missing later, starting
# with the old file or empty would hide the loss.
MARK_KEY = f"{DOMAIN}.shared_exists"
# what belongs to one charger; everything else is common
DEVICE_KEYS = ("sessions", "errors", "error_seq", "plug", "flags")
DEVICE_SETTINGS = ("plug_switch", "plug_power", "plug_energy", "plug_auto_off", "plug_off_delay_min")
# bookkeeping of the file itself, never part of a charger's data
META_KEYS = ("devices", "moved")


def shared_store(hass, key: str = SHARED_KEY) -> Store[dict[str, Any]]:
    return Store(hass, STORAGE_VERSION, key, atomic_writes=True)


def check_readable(path: Path) -> None:
    """A damaged file must stop the setup. Home Assistant would put it aside
    and start empty, and the old file would then be moved a second time."""
    try:
        content = path.read_bytes()
    except FileNotFoundError:
        return
    json.loads(content)["data"]


def fingerprint(old: dict[str, Any]) -> str:
    """Batteries and what the user has set. Version 1.x writes the rest by
    itself every day, that alone must not push the data of 2.0 aside."""
    part = {k: old.get(k) for k in ("cells", "types", "rules", "settings")}
    return sha256(json.dumps(part, sort_keys=True).encode()).hexdigest()


def charging(kind: dict[str, Any]) -> dict[str, Any]:
    """What a type says about charging: chemistry, current limits, programs."""
    return {k: kind.get(k) or None for k in ("chem", "max_ma", "test_cut_mv", "programs")}


def fits(cell: Any, types: list[dict[str, Any]]) -> bool:
    """False if the cell was set aside under a type that charges differently
    from the one with the same prefix now. It must never come back then."""
    if not isinstance(cell, dict) or "aside_type" not in cell:
        return True
    if not cell["aside_type"]:
        return False  # from another charger, its type is not known
    want = cell["aside_type"]
    return any(t["key"] == cell.get("model") and {**charging(t), **want} == charging(t) for t in types)


def mark_types(entries: Any, damaged: dict[str, Any]) -> None:
    """Note the chemistry of batteries set aside for want of their type (#100).

    The type may be created again with another chemistry. Known is only what
    the damaged type still says; None keeps the battery aside for good.
    """
    known: dict[Any, set[Any]] = {}
    for kind in clean._dict(damaged.get("types")).values():
        if isinstance(kind, dict) and isinstance(kind.get("key"), str):
            known.setdefault(kind["key"], set()).add(kind.get("chem") if isinstance(kind.get("chem"), str) else None)
    for cell in clean._dict(entries).values():
        if isinstance(cell, dict) and "aside_type" not in cell:
            model = cell.get("model")
            chems = known.get(model, set()) if isinstance(model, str) else set()
            chem = next(iter(chems)) if len(chems) == 1 else None
            cell["aside_type"] = {"chem": chem} if chem in r.CHEM_BY_NAME else None


def wrap(data: dict[str, Any], entry_id: str, others: dict[str, Any]) -> dict[str, Any]:
    """The charger's working data as one file, next to the other chargers."""
    settings = data.get("settings", {})
    device = {k: data[k] for k in DEVICE_KEYS if k in data}
    if "sessions" in device:
        device["sessions"] = {str(k): v for k, v in device["sessions"].items()}
    device["settings"] = {k: settings[k] for k in DEVICE_SETTINGS if k in settings}
    out = {k: v for k, v in data.items() if k not in DEVICE_KEYS and k not in META_KEYS}
    out["settings"] = {k: v for k, v in settings.items() if k not in DEVICE_SETTINGS}
    out["devices"] = {**others.get("devices", {}), entry_id: device}
    out["moved"] = others.get("moved", {})
    return out


def unwrap(stored: dict[str, Any], entry_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Opposite of wrap: (working data of this charger, the rest of the file)."""
    devices = clean._dict(stored.get("devices"))
    device = clean._dict(devices.get(entry_id))
    data = {k: v for k, v in stored.items() if k not in META_KEYS}
    data.update({k: device[k] for k in DEVICE_KEYS if k in device})
    data["settings"] = {**clean._dict(stored.get("settings")), **clean._dict(device.get("settings"))}
    others = {"devices": {k: v for k, v in devices.items() if k != entry_id},
              "moved": clean._dict(stored.get("moved"))}
    return data, others


async def write_verified(hass, key: str, payload: dict[str, Any]) -> None:
    """HA may log a write failure without raising it, so read it back."""
    await shared_store(hass, key).async_save(payload)
    if await shared_store(hass, key).async_load() != payload:
        raise HomeAssistantError("Speichern fehlgeschlagen. Speicherplatz und Schreibrechte prüfen.")


async def copy_curves(hass, old_key: str, state: dict[str, Any], codes: set[str]) -> dict[str, Any]:
    """Copy the curves of these batteries to the common archive, each read back.

    Always under new names: the common archive may hold curves of 2.0 with the
    old name, and a backup of its main file still refers to them.
    """
    source, target = CurveArchive(hass, old_key, state), CurveArchive(hass, SHARED_KEY, {})
    index = {}
    for code, token in clean._dict(state.get("index")).items():
        if code not in codes:
            continue
        curves = await source.store(token).async_load()
        if curves is None:
            _LOGGER.warning("Gespeicherte Messkurven von %s fehlen und werden nicht übernommen", code)
            continue
        index[code] = uuid4().hex
        await target.write(index[code], curves)
    pending = {c: deepcopy(v) for c, v in clean._dict(state.get("pending")).items() if c in codes}
    return {"index": index, "pending": pending, "removed": []}


def merge(shared: dict[str, Any], old: dict[str, Any]) -> tuple[dict[str, Any], set[str]]:
    """Add the batteries of another charger's old file (decision 23.12.2026).

    The common data win. Of two batteries with one number the one already
    there stays in use, the other is set aside and shown in the panel. So is a
    battery whose type charges differently from the common one of that name.
    """
    out, old = deepcopy(shared), deepcopy(old)
    for part in (out, old):  # before the types of the other one are added
        damaged = clean._dict(part.get("damaged"))
        mark_types(damaged.get("cells"), damaged)
    out["types"] = out.get("types") or deepcopy(r.DEFAULT_TYPES)
    types = {t.get("key"): t for t in out["types"] if isinstance(t, dict)}
    old_types = clean.types(old.get("types") or r.DEFAULT_TYPES)[0]
    own = {t["key"]: t for t in old_types}
    foreign = set()
    for t in old_types:
        known = types.get(t["key"])
        if known is None:
            out["types"].append(deepcopy(t))
        elif charging(known) != charging(t):
            foreign.add(t.get("key"))
    cells, taken = out.setdefault("cells", {}), set()
    aside = [(k, v) for k, v in clean._dict(clean._dict(old.get("damaged")).get("cells")).items()]
    for code, cell in clean._dict(old.get("cells")).items():
        model = cell.get("model") if isinstance(cell, dict) else None
        if code in cells or model in foreign or model not in own:
            if isinstance(cell, dict):
                cell.pop("aside_type", None)  # in use until now, an old note is stale
            aside.append((code, cell))
        else:
            cells[code] = deepcopy(cell)
            taken.add(code)
    if aside:
        kept = out.setdefault("damaged", {}).setdefault("cells", {})
        for code, cell in aside:
            cell = deepcopy(cell)
            if isinstance(cell, dict):
                # An entry set aside earlier has its note from mark_types. The
                # type of today may be a new one with another chemistry; with
                # the same one its current limit and programs count as well.
                kind = own.get(cell.get("model"))
                if "aside_type" not in cell:
                    cell["aside_type"] = charging(kind) if kind else None
                elif kind and cell["aside_type"] == {"chem": kind["chem"]}:
                    cell["aside_type"] = charging(kind)
            keep_aside(kept, code, cell)
    later = clean._dict(clean._dict(old.get("care")).get("later"))
    for key, until in later.items():
        if key.partition(":")[2] in taken:
            out.setdefault("care", {}).setdefault("later", {})[key] = until
    counts = clean._dict(clean._dict(old.get("unlabeled_stats")).get("counts"))
    stats = out.setdefault("unlabeled_stats", {"since": clean._dict(old.get("unlabeled_stats")).get("since"), "counts": {}})
    for action, n in counts.items():
        stats["counts"][action] = stats["counts"].get(action, 0) + n
    former = clean._dict(clean._dict(old.get("override_backup")).get("cells"))
    if former := {k: v for k, v in former.items() if k in taken}:
        out.setdefault("override_backup", {"ts": old["override_backup"].get("ts"), "cells": {}})["cells"].update(former)
    return out, taken


def release(own: dict[str, Any], taken: set[str]) -> dict[str, Any]:
    """Runs of batteries that were not taken over lose their number. The
    common list may have another battery of that number."""
    for sess in clean._dict(own.get("sessions")).values():
        if isinstance(sess, dict) and sess.get("cell") not in taken:
            sess["cell"] = None
    return own


def keep_aside(kept: dict[str, Any], key: str, value: Any) -> None:
    name, n = key, 2
    while name in kept and kept[name] != value:
        name, n = f"{key}#{n}", n + 1
    kept[name] = value


async def move(hass, entry_id: str, old_key: str, old: dict[str, Any], shared: dict[str, Any] | None) -> dict[str, Any]:
    """Take an old file over into the common one. Raises without having
    switched anything; the caller then goes on with the old file."""
    state = clean._dict(old.get("curve_archive"))
    moved = clean._dict((shared or {}).get("moved"))
    mark = fingerprint(old)
    if shared is None or entry_id in moved:
        if shared is not None:
            # An older version was used in between and its file is newer. Keep
            # what 2.0 had, under a name of its own.
            await write_verified(hass, f"{SHARED_KEY}.{int(time.time())}", shared)
        others = {"devices": {k: v for k, v in clean._dict((shared or {}).get("devices")).items() if k != entry_id},
                  "moved": moved}
        payload = wrap(deepcopy(old), entry_id, others)
        payload["curve_archive"] = await copy_curves(hass, old_key, state, set(clean._dict(old.get("cells"))))
    else:
        merged, taken = merge(shared, old)
        curves = await copy_curves(hass, old_key, state, taken)
        for part in ("index", "pending"):
            merged.setdefault("curve_archive", {"index": {}, "pending": {}, "removed": []})[part].update(curves[part])
        own = wrap(deepcopy(old), entry_id, {})
        merged.setdefault("devices", {})[entry_id] = release(own["devices"][entry_id], taken)
        payload = merged
    payload["moved"] = {**moved, entry_id: mark}
    await write_verified(hass, SHARED_KEY, payload)
    await remember(hass)
    return payload


async def remember(hass) -> None:
    try:
        await shared_store(hass, MARK_KEY).async_save({"since": int(time.time())})
    except Exception:  # noqa: BLE001 - tried again at every start, the move itself is done
        _LOGGER.warning("Merkdatei des gemeinsamen Speichers nicht geschrieben", exc_info=True)


async def is_missing(hass, shared: Any) -> bool:
    """The common file existed and is gone."""
    return shared is None and bool(await shared_store(hass, MARK_KEY).async_load())


def shares_batteries(shared: dict[str, Any], entry_id: str) -> bool:
    """True if the common list also holds what came from another charger."""
    return any(k != entry_id for part in ("devices", "moved") for k in clean._dict(shared.get(part)))


async def rescue(hass, entry_id: str, old_key: str, hub) -> None:
    """A charger is removed whose move had failed: its batteries stay too.
    Raises if they could not be taken over."""
    await hass.async_add_executor_job(check_readable, Path(shared_store(hass, old_key).path))
    old = await shared_store(hass, old_key).async_load()
    if hub.live:  # the running chargers own the common file
        if old and old.get("cells") and entry_id not in hub.moved:
            if not old.get("curve_archive"):
                raise HomeAssistantError("Umstellung aus einer Version vor 1.5 war nicht abgeschlossen")
            await hub.merge(entry_id, old_key, old)
            hub.managers[0].adopt()
            await hub.save_now()
        return
    await hub.settle()
    await hass.async_add_executor_job(check_readable, Path(shared_store(hass).path))
    shared = await shared_store(hass).async_load()
    if await is_missing(hass, shared):
        raise HomeAssistantError(f"{SHARED_KEY} fehlt")  # the old file is not the latest state
    if old and old.get("cells") and entry_id not in clean._dict((shared or {}).get("moved")):
        if not old.get("curve_archive"):
            raise HomeAssistantError("Umstellung aus einer Version vor 1.5 war nicht abgeschlossen")
        await move(hass, entry_id, old_key, old, shared)


async def forget(hass, entry_id: str, hub) -> None:
    """A charger was removed: drop its own part, keep batteries and history.

    "moved" stays. Without it a leftover old file could be taken over again.
    """
    if hub.live:
        if hub.devices.pop(entry_id, None) is not None:
            hub.save()
        return
    await hub.settle()
    store = shared_store(hass)
    await hass.async_add_executor_job(check_readable, Path(store.path))
    stored = await store.async_load()
    if stored and entry_id in clean._dict(stored.get("devices")):
        stored["devices"].pop(entry_id)
        await store.async_save(stored)


def usable(shared: Any, entry_id: str, old: dict[str, Any] | None) -> bool:
    """True if the common file is up to date for this charger."""
    if not isinstance(shared, dict):
        return False
    if not old:
        return True  # nothing to take over
    return clean._dict(shared.get("moved")).get(entry_id) == fingerprint(old)
