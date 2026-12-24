"""What all loaded chargers have in common while they run (#9).

There is one battery list, one set of rules and one file. Every manager works
on the same objects, so a change made at one charger is there for the others
at once and two chargers can never overwrite each other's data.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterator, MutableMapping
from copy import deepcopy
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.storage import Store

from . import clean, storage
from .archive import CurveArchive
from .const import CONF_ADDRESS, CONF_ENTITY_PREFIX, DOMAIN, STORAGE_VERSION

if TYPE_CHECKING:
    from .manager import MC3000Manager

_LOGGER = logging.getLogger(__name__)

HUB = f"{DOMAIN}_shared"
WRITE_TRIES = 3


class StorageBusy(HomeAssistantError):
    """Another charger cannot share its data right now; set up again later."""

    key = "storage_busy"  # message in strings.json


class StorageFull(StorageBusy):
    """Changes of before are still not on the disk."""

    key = "storage_full"


class Settings(MutableMapping):
    """Settings of one charger: its own ones and the common ones."""

    def __init__(self, own: dict[str, Any], common: dict[str, Any]) -> None:
        self._own, self._common = own, common

    def _part(self, key: str) -> dict[str, Any]:
        part = self._own if key in storage.DEVICE_SETTINGS else self._common
        return part.setdefault("settings", {})

    def __getitem__(self, key: str) -> Any:
        return self._part(key)[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self._part(key)[key] = value

    def __delitem__(self, key: str) -> None:
        del self._part(key)[key]

    def __iter__(self) -> Iterator[str]:
        yield from self._common.get("settings", {})
        yield from self._own.get("settings", {})

    def __len__(self) -> int:
        return len(self._common.get("settings", {})) + len(self._own.get("settings", {}))

    def __repr__(self) -> str:
        return repr(dict(self))


class ChargerData(MutableMapping):
    """Working data of one charger. Looks like one dict; what belongs to all
    chargers is the same object for each of them."""

    def __init__(self, own: dict[str, Any], common: dict[str, Any]) -> None:
        self.own, self.common = own, common
        self._settings = Settings(own, common)

    def _part(self, key: str) -> dict[str, Any]:
        return self.own if key in storage.DEVICE_KEYS else self.common

    def __getitem__(self, key: str) -> Any:
        return self._settings if key == "settings" else self._part(key)[key]

    def __setitem__(self, key: str, value: Any) -> None:
        if key == "settings":
            value = dict(value)
            for part, mine in ((self.own, True), (self.common, False)):
                part["settings"] = {k: v for k, v in value.items() if (k in storage.DEVICE_SETTINGS) is mine}
        else:
            self._part(key)[key] = value

    def __delitem__(self, key: str) -> None:
        del self._part(key)[key]

    def __iter__(self) -> Iterator[str]:
        yield from self.common
        yield from (k for k in self.own if k != "settings")

    def __len__(self) -> int:
        return sum(1 for _ in self)


def hub_of(hass: HomeAssistant) -> Hub:
    if HUB not in hass.data:
        hass.data[HUB] = Hub(hass)
    return hass.data[HUB]


class Hub:
    """The common data and the chargers that are loaded, in order of loading.

    With the last charger the hub retires and a new, empty one takes over. A
    hub is never emptied: a write still going on would save that emptiness.
    """

    def __init__(self, hass: HomeAssistant, before: Hub | None = None) -> None:
        self.hass = hass
        # These outlive the hub: one charger is loaded, merged, unloaded or
        # removed at a time, and all writes go through the same store.
        self.lock = before.lock if before else asyncio.Lock()
        self._write_lock = before._write_lock if before else asyncio.Lock()
        self.store: Store[dict[str, Any]] = before.store if before else storage.shared_store(hass)
        self.unsaved = before if before and not before.is_saved else None
        self.retired = False
        self.managers: list[MC3000Manager] = []
        # the only charger if it works with its file of version 1.x
        self.solo: MC3000Manager | None = None
        self.common: dict[str, Any] = {}
        self.devices: dict[str, Any] = {}  # own parts of chargers that are not loaded
        self.moved: dict[str, Any] = {}
        self.archive: CurveArchive | None = None
        self.health_cache: dict[str, dict[str, dict[str, Any]]] = {}
        # batteries a start is being prepared for: code -> (charger, slot)
        self.starting: dict[str, tuple[str, int]] = {}
        self._changes = self._saved = 0
        self._told = False

    # --------------------------------------------------------- joining

    @property
    def live(self) -> bool:
        return bool(self.managers)

    def attach(self, manager: MC3000Manager) -> None:
        if manager not in self.managers:
            self.managers.append(manager)
        self.devices.pop(manager.entry_id, None)
        if not self.is_saved:
            self.store.async_delay_save(self._written, 2)
        self.changed(None)

    def detach(self, manager: MC3000Manager) -> None:
        """The charger is unloaded. Its own part stays in the file."""
        if self.solo is manager:
            self._retire()
        if manager not in self.managers:
            return
        leader = self.leader
        self.devices[manager.entry_id] = deepcopy(own_payload(manager.data))
        self.managers.remove(manager)
        for code, (owner, _slot) in list(self.starting.items()):
            if owner == manager.entry_id:
                del self.starting[code]
        if not self.managers:
            self._retire()  # the next charger reads the file again
            return
        if leader is manager:
            self.leader.lead()
        self.changed(None)

    def _retire(self) -> None:
        if self.managers == [] and self.solo is None and not self.is_saved:
            self.store.async_delay_save(self._written, 2)  # the last write failed: once more
        self.retired = True
        self.solo = None
        if self.hass.data.get(HUB) is self:
            self.hass.data[HUB] = Hub(self.hass, self)

    async def settle(self) -> None:
        """A setup failed before its changes were written: write them first."""
        if self.unsaved:
            async with self._write_lock:
                if not await self._write(deepcopy(self.unsaved.payload())):
                    raise StorageFull("Speichern fehlgeschlagen. Speicherplatz und Schreibrechte prüfen.")
            self.unsaved = None

    async def _write(self, payload: dict[str, Any]) -> bool:
        """True if the data are on the disk: Home Assistant only logs a failed write."""
        await self.store.async_save(payload)
        # Read through a fresh Store, not a pending delayed save in memory.
        return await Store(self.hass, STORAGE_VERSION, self.store.key).async_load() == payload

    def check(self) -> None:
        """After waiting: the other chargers may be gone by now."""
        if self.retired or not self.live:
            raise StorageBusy("Das andere Ladegerät wurde gerade beendet")

    @property
    def is_saved(self) -> bool:
        return self._saved == self._changes

    @property
    def leader(self) -> MC3000Manager | None:
        """Reminders exist once, the first loaded charger looks after them."""
        return self.managers[0] if self.managers else self.solo

    # --------------------------------------------------------- the file

    def payload(self) -> dict[str, Any]:
        out = dict(self.common)
        out["devices"] = {**self.devices, **{m.entry_id: own_payload(m.data) for m in self.managers}}
        out["moved"] = self.moved
        return out

    @callback
    def save(self, source: MC3000Manager | None = None) -> None:
        if self.retired:
            return  # another hub owns the file now
        self._changes += 1
        if self.live:  # else attach does it: the charger being loaded is not part of the file yet
            self.store.async_delay_save(self._written, 2)
        self.changed(source)

    def _written(self) -> dict[str, Any]:
        self._saved = self._changes
        return self.payload()

    async def save_now(self) -> None:
        """Write and read back. Raises if the data are not on the disk."""
        async with self._write_lock:
            for _ in range(WRITE_TRIES):
                if self.retired:  # another hub owns the file now
                    if self.is_saved:
                        return
                    raise HomeAssistantError("Speichern abgebrochen, das Ladegerät wurde gerade beendet.")
                changes, payload = self._changes, deepcopy(self.payload())
                if await self._write(payload):
                    self._saved = changes
                    return
                self._saved = -1  # also if a delayed write counted as done before
                if changes == self._changes:
                    break  # nobody changed anything meanwhile: the write itself failed
        raise HomeAssistantError("Speichern fehlgeschlagen. Speicherplatz und Schreibrechte prüfen.")

    async def merge(self, entry_id: str, old_key: str, old: dict[str, Any]) -> None:
        """Add the old file of another charger while others are running.

        Copying the curves takes time and others go on working meanwhile, so
        the batteries are put together only afterwards, in one step.
        """
        _, wanted = storage.merge(self.payload(), old)
        curves = await storage.copy_curves(self.hass, old_key, clean._dict(old.get("curve_archive")), wanted)
        self.check()
        merged, taken = storage.merge(self.payload(), old)
        state = self.archive.state
        for part in ("index", "pending"):
            state[part].update({c: v for c, v in curves[part].items() if c in taken})
        # never used: nobody would find these files again
        state["removed"].extend(token for c, token in curves["index"].items() if c not in taken)
        own = storage.release(storage.wrap(deepcopy(old), entry_id, {})["devices"][entry_id], taken)
        for key in storage.META_KEYS:
            merged.pop(key, None)
        merged["curve_archive"] = state
        self.common.clear()
        self.common.update(merged)
        self.devices[entry_id] = own
        self.moved[entry_id] = storage.fingerprint(old)
        self.refresh()

    def refresh(self) -> None:
        """Batteries were replaced: nothing calculated before is valid."""
        self.health_cache.clear()
        for manager in self.managers:
            for model in list(manager.predictor.groups):
                manager.predictor.invalidate(model)

    # --------------------------------------------------------- the chargers

    @callback
    def changed(self, source: MC3000Manager | None) -> None:
        """Tell the cards of the other chargers, many changes at once."""
        if self._told or len(self.managers) < 2:
            return
        self._told = True

        @callback
        def tell() -> None:
            self._told = False
            for manager in list(self.managers):
                if not manager.closed:
                    manager.push()

        self.hass.loop.call_soon(tell)

    def busy(self, apart: MC3000Manager | None = None) -> dict[str, tuple[str, int]]:
        """Batteries in use at any charger: code -> (its entry, slot).

        A charger that is restarting, disabled or failed goes on charging by
        itself. Its runs count as they were saved until it is back or deleted.
        """
        own = apart.entry_id if apart else None
        out = {c: v for c, v in self.starting.items() if v[0] != own}
        for key, device in self.devices.items():
            if key != own and self.hass.config_entries.async_get_entry(key):
                for slot, sess in clean.sessions(deepcopy(clean._dict(device.get("sessions")))).items():
                    if sess.get("cell"):
                        out[sess["cell"]] = (key, slot)
        for manager in self.managers:
            if manager is not apart:
                out.update({code: (manager.entry_id, slot) for code, slot in manager.active_cells().items()})
        return out

    def name_of(self, entry_id: str) -> str:
        if name := self.names().get(entry_id):
            return name
        entry = self.hass.config_entries.async_get_entry(entry_id)  # disabled
        return entry.title if entry else "MC3000"

    def plug_owner(self, switch: str, apart: MC3000Manager, *, loaded: bool = False) -> str | None:
        """Entry of another charger with this plug, also if it is not loaded
        (unless only the loaded ones are asked for)."""
        if not switch:
            return None
        for manager in self.managers:
            if manager is not apart and manager.data["settings"]["plug_switch"] == switch:
                return manager.entry_id
        for key, device in self.devices.items() if not loaded else ():
            if (key != apart.entry_id and self.hass.config_entries.async_get_entry(key)
                    and clean._dict(device.get("settings")).get("plug_switch") == switch):
                return key
        return None

    def names(self) -> dict[str, str]:
        """Name of every charger that is set up and not disabled, each different."""
        registry = dr.async_get(self.hass)
        found: dict[str, tuple[str, str]] = {}
        for entry in self.hass.config_entries.async_entries(DOMAIN, include_ignore=False, include_disabled=False):
            address = str(entry.data.get(CONF_ADDRESS, ""))
            device = registry.async_get_device(
                identifiers={(DOMAIN, entry.data.get(CONF_ENTITY_PREFIX, address))})
            found[entry.entry_id] = ((device and device.name_by_user) or entry.title or "MC3000", address)
        names = [name for name, _ in found.values()]
        return {key: f"{name} ({address[-5:]})" if names.count(name) > 1 else name
                for key, (name, address) in found.items()}

    def overview(self) -> list[dict[str, Any]]:
        """For the switch between the chargers; empty with only one."""
        names = self.names()
        if len(names) < 2:
            return []
        loaded = {m.entry_id: m for m in [*self.managers, *([self.solo] if self.solo else [])]}
        out = []
        for key, name in names.items():
            m = loaded.get(key)
            out.append({
                "entry_id": key, "name": name, "loaded": m is not None,
                "connected": bool(m and m.connected),
                # not loaded: it goes on by itself, as saved
                "running": len(m.data["sessions"] if m else clean._dict(clean._dict(self.devices.get(key)).get("sessions"))),
                "errors": len(m.data["errors"]) if m else 0,
            })
        return out


def own_payload(data: Any) -> dict[str, Any]:
    """The part of one charger as it is written to the file."""
    own = dict(data.own) if isinstance(data, ChargerData) else {}
    if "sessions" in own:
        own["sessions"] = {str(k): v for k, v in own["sessions"].items()}
    return own
