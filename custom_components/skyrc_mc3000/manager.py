"""Runtime manager: polling, session tracking, cells, notifications, reminders."""

from __future__ import annotations

import asyncio
from copy import deepcopy
import logging
import re
import time
from collections import deque
from collections.abc import Callable
from typing import Any
from pathlib import Path

from homeassistant.util import dt as dt_util
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store

from . import care, clean, device, health, i18n, nimh, storage
from . import protocol as p
from . import rules as r
from .client import ChargerNotConnected, MC3000Client
from .plug import Plug
from .shared import ChargerData, StorageBusy, hub_of
from .archive import CurveArchive
from .migration import prepare_history, protect_legacy, resistance_dates
from .const import (
    DOMAIN,
    EVENT_SLOT_ERROR,
    EVENT_SLOT_FINISHED,
    POLL_INTERVAL_S,
    RECONNECT_DELAY_S,
    SLOTS,
    STORAGE_VERSION,
)

_LOGGER = logging.getLogger(__name__)

LEGACY_HISTORY_MAX = 200
VERIFY_INTERVAL_S = 2.0
VERIFY_TRIES = 7  # about 14 s
# Typical cell voltage while charging, for the power estimate (V).
# Above this total the MC3000 may lower currents on its own.
POWER_LIMIT_W = 40.0
# Longest gap between two readings that still counts as "watched the whole
# time". Longer gaps happen while HA restarts or the charger is out of reach.
MAX_GAP_S = 90
SESSION_SAVE_S = 300
# chart samples kept per run; halved when full, so long runs stay small
LOG_EVERY_S = 30
LOG_MAX = 400
CURVE_POINTS = 150
# a shorter charge or discharge in a cycle is a wrong reading, no step
MIN_STEP_S = 60
DAY = 86400

# allowed range of the numeric settings
SETTING_RANGES = {"li_idle_days": (7, 730), "test_due_days": (30, 1825), "ni_refresh_after": (1, 100),
                  "plug_off_delay_min": (0, 240)}
# entity settings and the domain each must belong to
ENTITY_SETTINGS = {"plug_switch": "switch", "plug_power": "sensor", "plug_energy": "sensor"}
# a session that never got going is dropped after this time
START_TIMEOUT_S = 120
# notify when the charger stays out of reach this long during a run
LOST_NOTIFY_S = 120
# wait before reading a slot back after STOP
STOP_CHECK_S = 0.5
# reads without an answer in a row until the link counts as lost and is rebuilt
SILENT_LIMIT = 3
# readings until a check after the start is settled: low current or a discharge
LATE_READS = 20
# close to its end a discharge may rightly run with a lower current
DISCHARGE_END_MV = 200
# up to this much above its end voltage a battery that will not discharge is empty
EMPTY_NEAR_MV = 100
NOT_STARTED = "Schacht ist nicht angelaufen"
# advice at the start, same wording as in the battery details
LEVEL_WARNING = {"check": "Nachprüfung empfohlen", "limited": "Eingeschränkt verwendbar", "retire": "Ausmustern empfohlen"}

DEFAULT_SETTINGS: dict[str, Any] = {
    "notify_targets": [],  # e.g. ["mobile_app_iphone_peter", "mobile_app_iphone_anna"]
    "reminder_targets": [],
    "care_time": "19:00",
    "li_idle_days": 180,
    "test_due_days": 365,
    "ni_refresh_after": 10,  # manual: Refresh about every ten cycles
    # chemistries offered in profiles, program choice and for new cells
    "chemistries": ["ni", "li"],
    # F14: order and "•••" per chemistry; empty means the defaults
    "program_order": {},
    # page a notification opens on the phone (panel or a dashboard)
    "notify_url": "/mc3000",
    # smart plug in front of the charger (all optional)
    "plug_switch": "",
    "plug_power": "",
    "plug_energy": "",
    "plug_auto_off": False,
    "plug_off_delay_min": 2,
    # shown on the card and in the panel alike
    "emergency_button": True,
    # voltage also fits another chemistry: warn for registered batteries too.
    # Without a number the warning always appears.
    "overlap_warning": True,
}


def _slots_text(slots: list[int], one: str, many: str) -> str:
    """'Schacht 2 läuft' / 'Schacht 2 und 3 laufen' (slots zero-based)."""
    nums = [str(s + 1) for s in slots]
    if len(nums) == 1:
        return f"Schacht {nums[0]} {one}"
    return f"Schacht {', '.join(nums[:-1])} und {nums[-1]} {many}"


def _now() -> float:
    """Wall clock; a function so tests can move time forward."""
    return time.time()


STORAGE_NEAR_MV = 100  # so close to the storage voltage a run may end at once


def _current_verdict(chemistry: str, st: p.SlotStatus, want_ma: int, power_limited: bool, storage_mv: int = 0) -> str:
    """'ok', 'wait' (still ramping), 'high' or 'low' for the live current."""
    c = r.CHEMISTRIES[chemistry]
    have = st.current_ma
    if have > want_ma * 1.15 + 50:
        return "high"
    if have >= want_ma * 0.85 - 30:
        return "ok"
    if power_limited:
        return "ok"
    cv_mv = c.cv_mv
    if cv_mv and storage_mv:
        # the charge to the storage voltage ends earlier, so does its last phase
        cv_mv = storage_mv - (c.charge_mv[0] - cv_mv)
    if cv_mv and st.status == p.STATUS_CHARGE and st.voltage_mv >= cv_mv:
        return "ok"  # constant-voltage phase, current falls on purpose
    if c.soft_mv and st.status == p.STATUS_CHARGE and st.voltage_mv < c.soft_mv and have > 0:
        # deeply discharged: the charger's own soft charge uses a small current
        # until the cell passes its threshold (device setting "Soft Charge").
        # Keep reading, so a current that later turns out too high is caught.
        return "soft"
    return "wait"  # still ramping up; too low if it stays like this


def _fmt_mah(v: int | None) -> str:
    return f"{v} mAh" if v is not None else "–"



def _stats(value: Any) -> dict[str, Any]:
    """Statistics of runs without battery ID; a damaged entry starts again."""
    if isinstance(value, dict) and isinstance(value.get("counts"), dict):
        counts = {str(k): int(v) for k, v in value["counts"].items() if isinstance(v, (int, float))}
        since = value.get("since")
        return {"since": int(since) if isinstance(since, (int, float)) and since > 0 else int(time.time()), "counts": counts}
    return {"since": int(time.time()), "counts": {}}

class MC3000Manager:
    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        client_factory: Callable[[Callable[[], None]], Any],
        title: str = "MC3000",
    ) -> None:
        self.hass = hass
        self.entry_id = entry_id
        self.title = title
        self.client: MC3000Client = client_factory(self._on_disconnect)
        self.hub = hub_of(hass)  # what all chargers have in common
        self._store: Store[dict[str, Any]] = self.hub.store
        # file of version 1.x, written only if its move into the common one failed
        self._old_store = storage.shared_store(hass, f"{DOMAIN}.{entry_id}")
        self._shared = True  # False: the old file is in use
        self._load_notes: list[str] = []
        self._aside = 0  # batteries of an old file that could not be taken over
        # Only used to import the old combined file or after a failed migration.
        self._curves_store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.{entry_id}.curves"
        )
        self.device = device.Device(self)
        self.predictor = nimh.Predictor(self)
        self._legacy_curves = None
        self._archive = None
        self._curve_task = None
        self.data: ChargerData | dict[str, Any] = {}
        self.statuses: dict[int, p.SlotStatus] = {}
        self.basic: p.BasicSettings | None = None
        self.version: dict[str, str] = {}
        self.banners: list[dict[str, Any]] = []
        # chart of the last finished run per slot (memory only)
        self.last_logs: dict[int, dict[str, Any]] = {}
        # battery and program of a finished run, until it is taken out (memory only)
        self._last_runs: dict[int, dict[str, Any]] = {}
        # one start at a time: plan, write, start and verify belong together
        self._start_lock = asyncio.Lock()
        # slots stopped by the user while a start is in progress
        self._cancelled: set[int] = set()
        self._health_cache = self.hub.health_cache
        self.closed = False
        self._flushed = False  # after the last write on unload nothing may follow
        self._hurry = False
        self._slot_seen: dict[int, float] = {}  # last answer per slot
        self._mute_sent: set[int] = set()
        self.read_signal: Callable[[], dict[str, Any] | None] | None = None
        self.last_signal: dict[str, Any] = {}  # the charger sends no advertisement while linked
        self._silent = 0  # reads in a row the charger did not answer
        self._ended: dict[int, tuple[str, str]] = {}  # runs that ended while a start was still checked
        self.last_error: str | None = None
        self.last_connected_at: float | None = None
        self.last_reading_at: float | None = None
        self.disconnect_count = 0
        self.last_disconnect_at: float | None = None
        self.diagnostic_events: deque[tuple[float, str, int | None]] = deque(maxlen=10)
        # last start the charger did not carry out, for the diagnostics only
        self.failed_start: dict[str, Any] | None = None
        self.last_start: dict[str, Any] | None = None  # the last one that worked
        self._start_trace: dict[int, dict[str, Any]] = {}
        self._reserved: dict[str, tuple[str, int]] = {}  # batteries of the start going on
        self._listeners: list[Callable[[], None]] = []
        self._task: asyncio.Task | None = None
        self._care = care.Care(self)
        self._stopping = False
        self._running = False
        self._wake = asyncio.Event()
        self._banner_seq = 0
        # error banners mirrored to the HA notifications and phone pushes
        self._error_unsubs: list[Any] = []
        # texts the integration writes itself follow the system language
        self.t: i18n.Translator = i18n.GERMAN
        self.plug = Plug(hass, self)
        # full reads of all slots so far (the plug waits for a fresh one)
        self.poll_seq = 0
        # charger out of reach while runs are going
        self._lost_since: float | None = None
        self._lost_sent = False

    # ------------------------------------------------------------ lifecycle

    async def async_load(self) -> None:
        # Nothing may wait before the lock: Home Assistant sets the entries up
        # in the order they were added, and the first one's batteries count.
        async with self.hub.lock:
            self.device.texts = await self.hass.async_add_executor_job(device.languages)
            self.hub.detach(self)  # loaded again
            hub = self.hub = hub_of(self.hass)
            await hub.settle()
            if hub.solo not in (None, self):
                raise StorageBusy("Ein anderes Ladegerät arbeitet noch mit der Datei der Version 1.x")
            self._store, self._health_cache = hub.store, hub.health_cache
            self._single_result = True
            if hub.live:
                await self._join()
            else:
                stored = await self._load_common()
                if stored is None:
                    stored = await self._load_old()
                self._take(stored)
            if self._shared:
                hub.attach(self)
            else:
                hub.solo = self
            if "merged" in self._load_notes and len(hub.managers) > 1:
                try:
                    await hub.save_now()  # after a crash it would be merged again
                except HomeAssistantError:
                    _LOGGER.exception("Die übernommenen Akkus sind noch nicht gespeichert")
                    hub.save()

    async def _join(self) -> None:
        """Other chargers are running: use their batteries, add those of an old file."""
        hub = self.hub
        known = self.entry_id in hub.moved
        try:
            await self.hass.async_add_executor_job(storage.check_readable, Path(self._old_store.path))
        except (OSError, ValueError, KeyError, TypeError):
            if not known:
                raise
            _LOGGER.warning("Die Datei der Version 1.x ist beschädigt. Sie wird nicht mehr gebraucht.")
            old = None
        else:
            if not known:
                await self.hass.async_add_executor_job(
                    protect_legacy, Path(self._old_store.path), Path(self._curves_store.path))
            old = await self._old_store.async_load()
        hub.check()
        if known:
            if old and hub.moved[self.entry_id] != storage.fingerprint(old):
                self._load_notes.append("kept")
                hub.moved[self.entry_id] = storage.fingerprint(old)
        elif old or await self._curves_store.async_load():
            old = await self._read_old()
            if not self._single_result:
                self._load_notes.clear()
                raise StorageBusy("Die Akkudaten der Version 1.x konnten nicht vorbereitet werden")
            aside = len(clean._dict(hub.common.get("damaged")).get("cells") or {})
            await hub.merge(self.entry_id, self._old_store.key, old)
            self._load_notes.append("merged")
            # nothing may come in between: the batteries of the old file are not checked yet
            self._take(self._whole(hub.devices.get(self.entry_id, {})))
            hub.refresh()
            self._aside = len(clean._dict(self.data.get("damaged")).get("cells") or {}) - aside
            return
        hub.check()
        own = hub.devices.get(self.entry_id, {})
        settings = clean.settings(own.get("settings"), DEFAULT_SETTINGS)
        self._archive = hub.archive
        self.data = ChargerData({
            **self._own_part(own), "sessions": clean.sessions(clean._dict(own.get("sessions"))),
            "settings": {k: settings[k] for k in storage.DEVICE_SETTINGS},
        }, hub.common)
        self._after_load()

    def _whole(self, own: dict[str, Any]) -> dict[str, Any]:
        common = self.hub.common
        return {**common, **own, "settings": {**common.get("settings", {}), **own.get("settings", {})}}

    def adopt(self) -> None:
        """Batteries of a removed charger were added: check them like after loading."""
        own = self.data.own  # the runs going on stay the same objects
        self._take(self._whole(own))
        self.data = ChargerData(own, self.hub.common)
        for m in self.hub.managers:
            m.data = ChargerData(m.data.own, self.hub.common)
        self.hub.refresh()
        self.hub.save()

    @staticmethod
    def _own_part(stored: dict[str, Any]) -> dict[str, Any]:
        return {
            "sessions": stored.get("sessions", {}),
            "flags": stored.get("flags", []),
            "plug": clean._dict(stored.get("plug")),
            # error notices stay until confirmed in the card (also over restarts)
            "errors": clean.errors(stored.get("errors")),
            # last banner number, so a restart never reuses one (old pushes carry it)
            "error_seq": stored["error_seq"] if type(stored.get("error_seq")) is int else 0,
        }

    def _after_load(self) -> None:
        self._banner_seq = max([b.get("id", 0) for b in self.data["errors"]] + [self.data["error_seq"]])
        switch = self.data["settings"]["plug_switch"]
        # Only those that run already: of two in the file the first one keeps it.
        if self.hub.plug_owner(switch, self, loaded=True):
            # one socket for two chargers: switching off after one run would cut the other
            for key in ("plug_switch", "plug_power", "plug_energy"):
                self.data["settings"][key] = ""
            self.data["settings"]["plug_auto_off"] = False
            self._load_notes.append("plug")

    def _take(self, stored: dict[str, Any]) -> None:
        """Check the loaded data and work with them from now on."""
        self._health_cache.clear()
        if self._single_result:
            state = stored.setdefault("curve_archive", {"index": {}, "pending": {}, "removed": []})
            if self._shared:
                if self.hub.archive is None or self.hub.archive.state is not state:
                    self.hub.archive = CurveArchive(self.hass, self._store.key, state, self.hub.save_now)
                self._archive = self.hub.archive
            else:
                self._archive = CurveArchive(self.hass, self._store.key, state, self._save_main)
        data = {
            "single_result": self._single_result,
            **({"curve_archive": state} if self._archive else {}),
            "cells": stored.get("cells", {}),
            "rules": clean.rules(stored.get("rules")),
            "settings": clean.settings(stored.get("settings"), DEFAULT_SETTINGS),
            # finished runs without battery ID per program (decision 18.12.2026); the
            # old list of recent unlabeled charges ("unlabeled") is dropped
            "unlabeled_stats": _stats(stored.get("unlabeled_stats")),
            "care": clean._dict(stored.get("care")),
            "reminder_sent": clean._dict(stored.get("reminder_sent")),
            "types": stored.get("types") or [dict(t) for t in r.DEFAULT_TYPES],
            # batteries and types that could not be used (see clean.py), kept as they were
            **({"damaged": stored["damaged"]} if isinstance(stored.get("damaged"), dict) else {}),
            # former fixed values per battery (F13), kept unused until released
            **({"override_backup": stored["override_backup"]} if stored.get("override_backup") else {}),
        }
        data["settings"]["care_intervals"] = care.intervals(data["settings"])
        if self._shared:
            common = self.hub.common
            settings = data.pop("settings")
            common.clear()
            common.update(data)
            self.data = ChargerData(self._own_part(stored), common)
            self.data["settings"] = settings
        else:
            self.data = {**data, **self._own_part(stored)}
        self._after_load()
        good, bad = clean.types(self.data["types"])
        self.data["types"] = good or [dict(t) for t in r.DEFAULT_TYPES]
        if bad:
            self._keep_damaged("types", {str(i): t for i, t in enumerate(bad)})
        for t in self.data["types"]:
            # old start value for generic 18650 (taken from the Samsung 30Q)
            if t.get("key") == "18" and t.get("label") == "18650 Li-Ion" and t.get("max_ma") == 3000:
                t["max_ma"] = 1500
        r.set_models(self.data["types"])
        # batteries set aside earlier come back once their type exists again
        aside = clean._dict(self.data.get("damaged", {}).pop("cells", None))
        storage.mark_types(aside, self.data.get("damaged", {}))
        current = clean._dict(self.data["cells"])
        renamed = {k: aside.pop(k) for k in list(aside) if "#" in k}  # second entry of one number
        unfit = {k: aside.pop(k) for k in list(aside) if not storage.fits(aside[k], self.data["types"])}
        self.data["cells"], bad_cells = clean.cells({**aside, **current})
        storage.mark_types(bad_cells, self.data.get("damaged", {}))
        # same number created anew meanwhile: the old entry stays set aside
        # (one call each, so entries of the same number never replace each other)
        reused = {k: c for k, c in aside.items() if k in current}
        for entries in (bad_cells, reused, unfit, *({k.split("#")[0]: c} for k, c in renamed.items())):
            if entries:
                self._keep_damaged("cells", entries)
        self.data["sessions"] = clean.sessions(self.data["sessions"])
        for c in self.data["cells"].values():
            if c.get("ir") and not c.get("ir_ts") and self._single_result:
                c["ir_ts"] = resistance_dates(c)
            c.pop("retired", None)  # feature removed
            c.pop("aside_type", None)  # fits again, back in use
        self._backup_overrides()

    async def _load_common(self) -> dict[str, Any] | None:
        """This charger's data from the common file, None if an old file is to be read."""
        await self.hass.async_add_executor_job(storage.check_readable, Path(self._store.path))
        shared = await self._store.async_load()
        if await storage.is_missing(self.hass, shared):
            raise ValueError(f"{self._store.key} fehlt")
        if shared is not None:
            await storage.remember(self.hass)
        if shared is not None and self.entry_id in clean._dict(shared.get("moved")):
            try:
                await self.hass.async_add_executor_job(storage.check_readable, Path(self._old_store.path))
            except (OSError, ValueError, KeyError, TypeError):
                _LOGGER.warning("Die Datei der Version 1.x ist beschädigt. Sie wird nicht mehr gebraucht.")
                return self._unwrap(shared)
        else:
            # before Home Assistant reads the old file: it puts a damaged one aside
            await self.hass.async_add_executor_job(
                protect_legacy, Path(self._old_store.path), Path(self._curves_store.path)
            )
        old = await self._old_store.async_load()
        if shared is None and not old and not await self._curves_store.async_load():
            shared = {}  # a new installation
        if not storage.usable(shared, self.entry_id, old):
            moved = clean._dict((shared or {}).get("moved"))
            if self.entry_id not in moved or not storage.shares_batteries(shared, self.entry_id):
                return None
            # Version 1.x ran in between. Its file knows only this charger,
            # the common list must not lose the batteries of the others.
            self._load_notes.append("kept")
            shared["moved"] = {**moved, self.entry_id: storage.fingerprint(old)}
        return self._unwrap(shared)

    def _unwrap(self, shared: dict[str, Any]) -> dict[str, Any]:
        stored, others = storage.unwrap(shared, self.entry_id)
        self.hub.devices, self.hub.moved = others["devices"], others["moved"]
        return stored

    async def _read_old(self) -> dict[str, Any]:
        """File of version 1.x with its curves in single files."""
        stored = await self._old_store.async_load() or {}
        state = stored.get("curve_archive")
        if state is None:
            logs = await self._curves_store.async_load() or {}
            state = {"index": {}, "pending": {}, "removed": []}
            archive = CurveArchive(self.hass, self._old_store.key, state)
            if stored or logs:
                try:
                    candidate = await self.hass.async_add_executor_job(
                        prepare_history, Path(self._old_store.path), Path(self._curves_store.path),
                        stored, logs,
                    )
                    await archive.migrate(logs)
                    candidate["curve_archive"] = state
                    # Validate a complete round trip before switching the main file.
                    stage = Store(self.hass, STORAGE_VERSION, self._old_store.key + ".stage",
                                  private=True, atomic_writes=True)
                    await stage.async_save(candidate)
                    if await stage.async_load() != candidate:
                        raise HomeAssistantError("Prüfung der übernommenen Daten fehlgeschlagen")
                    await stage.async_remove()
                    await self._old_store.async_save(candidate)
                    if await self._old_store.async_load() != candidate:
                        raise HomeAssistantError("Umschaltung fehlgeschlagen")
                except Exception:
                    _LOGGER.exception("Übernahme fehlgeschlagen. Bisherige Speicherung bleibt aktiv. "
                                      "Bitte freien Speicherplatz und Schreibrechte prüfen.")
                    self._single_result = False
                    self._legacy_curves = logs
                    self._load_notes.append("failed")
                else:
                    stored = candidate
                    # The verified ZIP remains untouched. The superseded working
                    # file must not retain deleted cells or be loaded again.
                    if logs:
                        try:
                            await self._curves_store.async_remove()
                        except OSError:
                            _LOGGER.warning("Alte Kurvendatei konnte nicht entfernt werden.")
        if self._single_result:
            stored["curve_archive"] = state
        return stored

    async def _load_old(self) -> dict[str, Any]:
        """Data of version 1.x, taken over into the common file if possible."""
        stored = await self._read_old()
        if self._single_result:
            try:
                shared = await self._store.async_load()
                again = shared is not None and self.entry_id in clean._dict(shared.get("moved"))
                payload = await storage.move(self.hass, self.entry_id, self._old_store.key, stored, shared)
            except Exception:
                _LOGGER.exception("Umzug in den gemeinsamen Speicher fehlgeschlagen. Die bisherige Datei bleibt in Gebrauch.")
                self._load_notes.append("failed")
            else:
                if again:
                    self._load_notes.append("again")
                elif shared is not None:
                    self._load_notes.append("merged")
                return self._unwrap(payload)
        self._store = self._old_store
        self._shared = False
        return stored

    @property
    def uses_shared_storage(self) -> bool:
        return self._shared

    def _tell_load_notes(self) -> None:
        texts = {
            "plug": self.t("„{name}“ hatte dieselbe Steckdose wie ein anderes Ladegerät. Sie wurde dort entfernt, sonst würde das Ausschalten auch das andere Ladegerät treffen. Ordne unter „Einstellungen“ eine eigene Steckdose zu.", name=self.name),  # noqa: E501
            "merged": self.t("Die Akkus von „{name}“ sind jetzt in der gemeinsamen Akkuliste. Für alle Akkus gelten die gemeinsamen Regeln und Programme. Prüfe vor dem nächsten Laden Ladeströme und Spannungsgrenzen unter „Programme & Regeln“.", name=self.name)
            + (" " + (self.t("Ein Akku wurde nicht übernommen, zum Beispiel wegen doppelter Nummer. Der Tab „Akkus“ zeigt ihn.") if self._aside == 1 else self.t("{n} Akkus wurden nicht übernommen, zum Beispiel wegen doppelter Nummern. Der Tab „Akkus“ zeigt sie.", n=self._aside)) if self._aside > 0 else ""),  # noqa: E501
            "kept": self.t("Zwischenzeitlich lief eine Version vor 2.0. Bei mehreren Ladegeräten gelten weiter die Akkudaten aus 2.0. Ladungen und Tests aus der älteren Version sind nicht enthalten."),  # noqa: E501
            "failed": self.t("Die Akkudaten konnten nicht in den gemeinsamen Speicher umziehen. Die Integration arbeitet mit der bisherigen Datei weiter und versucht es beim nächsten Start erneut. Prüfe den freien Speicherplatz."),  # noqa: E501
            "again": self.t("Zwischenzeitlich lief eine Version vor 2.0 und hat Akkudaten geändert. Es gelten jetzt die Daten aus dieser Version. Ladungen und Tests, die du vorher mit 2.0 erfasst hast, fehlen. Brauchst du sie zurück, spiele ein Home-Assistant-Backup aus dieser Zeit ein."),  # noqa: E501
        }
        for note in self._load_notes:
            try:
                from homeassistant.components import persistent_notification

                persistent_notification.async_create(
                    self.hass, texts[note], title=self.t("SkyRC MC3000: Akkudaten"),
                    notification_id=f"{DOMAIN}_storage_{note}")
            except Exception:  # noqa: BLE001 - it is in the log too
                _LOGGER.debug("storage notification failed", exc_info=True)
        self._load_notes.clear()

    def _keep_damaged(self, kind: str, entries: dict[str, Any]) -> None:
        """Set unusable entries aside instead of deleting them without a word."""
        _LOGGER.error("%s Einträge unter „%s“ sind beschädigt oder unbekannt und werden nicht verwendet: %s",
                      len(entries), kind, ", ".join(entries))
        kept = self.data.setdefault("damaged", {}).setdefault(kind, {})
        for key, value in entries.items():
            storage.keep_aside(kept, key, value)

    def damaged_view(self) -> dict[str, list[Any]]:
        kept = self.data.get("damaged", {})
        # a type that exists again needs no notice any more
        types = [str(e.get("key") or k) if isinstance(e, dict) else k for k, e in clean._dict(kept.get("types")).items()]
        cells = clean._dict(kept.get("cells"))
        lost, reused, unfit = {}, {}, {}
        for key, cell in cells.items():
            code = key.split("#")[0]
            kind = clean._dict(cell).get("aside_type") or {}
            name = r.CHEM_BY_NAME.get(kind.get("chem"))
            chem = r.CHEMISTRIES[name[0]].label if name else None
            if chem and cell.get("model") not in r.MODELS:
                lost[code] = chem  # helped by creating the type again
            elif not storage.fits(cell, self.data["types"]):
                unfit[key] = {"code": code, "chem": chem, "max_ma": kind.get("max_ma")}
            elif code in self.data["cells"]:
                reused[code] = True
            else:
                lost[code] = None
        return {"cells": [{"code": k, "chem": v} for k, v in lost.items()], "unfit": list(unfit.values()), "reused": list(reused),
                "types": [k for k in types if k not in r.MODELS]}

    def _backup_overrides(self) -> None:
        """F13: fixed values per battery give way to programs per type. Move
        them to a backup the owner reviews and releases; nothing is lost."""
        moved = {}
        for code, c in self.data["cells"].items():
            ov = c.pop("overrides", None)
            if ov:
                moved[code] = {"model": c.get("model"), "capacity_mah": c.get("capacity_mah"), "overrides": ov}
        if moved:
            backup = self.data.setdefault("override_backup", {"ts": time.time(), "cells": {}})
            backup["cells"].update(moved)
            self._save()
            n = len(moved)
            try:
                from homeassistant.components import persistent_notification

                persistent_notification.async_create(
                    self.hass,
                    self.t(
                        "1 Akku hatte feste Werte je Programm. " if n == 1 else "{n} Akkus hatten feste Werte je Programm. ", n=n
                    )
                    + self.t("Sie gelten ab jetzt nicht mehr, es gelten die Programme des Akkutyps. Die bisherigen Werte stehen im Panel unter Akkutypen → Frühere Werte je Akku."),  # noqa: E501
                    title=self.t("SkyRC MC3000: feste Werte umgestellt"),
                    notification_id=f"{DOMAIN}_override_backup",
                )
            except Exception:  # noqa: BLE001 - the list in the panel stays the source
                _LOGGER.debug("notification about moved values failed", exc_info=True)

    def override_backup_view(self) -> list[dict[str, Any]]:
        """Former fixed values per battery, for the list in the panel."""
        out = []
        for code, b in sorted((self.data.get("override_backup") or {}).get("cells", {}).items()):
            for action, vals in (b.get("overrides") or {}).items():
                out.append({"code": code, "model": b.get("model"), "capacity_mah": b.get("capacity_mah"),
                            "action": action, "action_label": r.ACTION_LABEL.get(action, action), "values": vals})
        return out

    def override_backup_clear(self) -> None:
        self.data.pop("override_backup", None)
        self._dismiss_bell(f"{DOMAIN}_override_backup")  # the note at the bell is done with the list
        self._save()
        self._notify_listeners()

    def save(self) -> None:
        self._save()

    def _save(self) -> None:
        if self._flushed:
            return  # unloaded: a new instance owns the file now
        if self._shared:
            self.hub.save(self)
        else:
            self._store.async_delay_save(self._payload, 2)

    def _payload(self) -> dict[str, Any]:
        if self._shared:
            return self.hub.payload()
        return self.data | {"sessions": {str(k): v for k, v in self.data["sessions"].items()}}

    async def async_start(self) -> None:
        self.t = await i18n.async_translator(self.hass)

        async def _language_changed(_event: Any) -> None:
            self.t = await i18n.async_translator(self.hass)

        self._error_unsubs.append(self.hass.bus.async_listen("core_config_updated", _language_changed))
        self._tell_load_notes()
        self.plug.setup()
        if self._archive and (self._archive.state["pending"] or self._archive.state["removed"]):
            self._queue_curves()
        self._task = self.hass.async_create_background_task(
            self._run(), f"{DOMAIN}_poll_{self.entry_id}"
        )
        self._running = True
        if self.hub.leader in (None, self):
            self._care.start()
        self._start_error_sync()

    @property
    def care(self) -> care.Care:
        """Reminders are common, the first charger looks after them."""
        return (self.hub.leader or self)._care

    def lead(self) -> None:
        """The charger that looked after the reminders is gone."""
        if self._running and not self.closed:
            self._care.start()

    @property
    def name(self) -> str:
        return self.hub.names().get(self.entry_id, self.title)

    @property
    def is_one_of_many(self) -> bool:
        return len(self.hub.names()) > 1

    def detach(self) -> None:
        self.hub.detach(self)

    async def async_stop(self) -> None:
        self._stopping = True
        # tell open cards to subscribe again (they reach the reloaded entry)
        self.closed = True
        self._notify_listeners()
        self._listeners.clear()
        self.plug.teardown()
        for unsub in self._error_unsubs:
            unsub()
        self._error_unsubs.clear()
        self._wake.set()
        self._care.stop()
        self.device.clear()
        if self.predictor.task:
            self.predictor.task.cancel()
            await asyncio.gather(self.predictor.task, return_exceptions=True)
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
        await self.client.disconnect()
        async with self.hub.lock:
            try:
                await self.flush()
            finally:
                self._flushed = True
                self.detach()

    @callback
    def wake(self) -> None:
        """Advertisement seen: reconnect right away if we are not connected."""
        if not self.client.connected:
            self._wake.set()

    @callback
    def notify(self) -> None:
        self._notify_listeners()

    @callback
    def push(self) -> None:
        """Something changed at another charger."""
        self._notify_listeners()

    def _overlap_warning(self, slot: int, model: r.BatteryModel, cell: str | None) -> str | None:
        """Warn when the voltage also fits another switched-on chemistry.

        The start check can only compare the voltage with the chosen type. If
        another chemistry is plausible at that voltage, a wrong number on the
        cell would go unnoticed and the cell could be charged with the wrong
        program.
        """
        if cell and not self.data["settings"]["overlap_warning"]:
            return None
        st = self.statuses.get(slot)
        if st is None or st.stale or not st.voltage_mv:
            return None
        others = [
            c.label
            for k, c in r.CHEMISTRIES.items()
            if k != model.chemistry and self.chem_enabled(k)
            and c.voltage_window[0] <= st.voltage_mv <= c.voltage_window[1]
        ]
        if not others:
            return None
        also = " und ".join([", ".join(others[:-1]), others[-1]] if len(others) > 1 else others)
        who = cell or model.label
        return (
            f"Achtung, Akkunummer prüfen: {r._v(st.voltage_mv)} passt auch zu {also}. "
            f"Die Spannung allein unterscheidet diese Chemien nicht sicher. Prüfe auf dem Aufkleber, "
            f"ob der Akku in Schacht {slot + 1} wirklich {who} ({r.chemistry_of(model).label}) ist. "
            "Mit dem falschen Programm wird er mit falscher Spannung geladen: Er kann überladen werden, "
            "heiß werden oder Schaden nehmen."
        )

    def _offered(self, m: r.BatteryModel, own: bool) -> list[dict[str, Any]]:
        """Programs for the program choice in the order of the chemistry;
        "more" ones sit behind "•••" (F14). At least one stays in front."""
        if not self.chem_enabled(m.chemistry):
            return []  # a switched-off chemistry offers no programs; the card says why
        order, hidden = r.program_order(m.chemistry, self.data["settings"])
        avail = r.programs_for(m, own)
        keys = [a for a in order if a in avail]
        if keys and all(a in hidden for a in keys):
            hidden = hidden - {keys[0]}
        return [{"key": a, "label": r.program_label(m, a, own), "more": a in hidden} for a in keys]

    def chem_enabled(self, chemistry: str) -> bool:
        return chemistry in self.data["settings"].get("chemistries", ["ni", "li"])

    def chem_off_reason(self, model: r.BatteryModel) -> str:
        return f"{r.CHEMISTRIES[model.chemistry].label} ist in den Einstellungen abgeschaltet"

    @property
    def start_lock(self) -> asyncio.Lock:
        return self._start_lock

    def send_plain(
        self, title: str, message: str, actions: list[dict[str, str]] | None = None, hint: str | None = None,
        tag: str | None = None,
    ) -> None:
        self._send(title, message, self.data["settings"]["notify_targets"], actions, hint, tag=tag)

    @callback
    @staticmethod
    def _run_label(sess: dict[str, Any]) -> str:
        """Battery number or type; the type may have been deleted meanwhile."""
        model = r.MODELS.get(sess.get("model"))
        return sess.get("cell") or (model.label if model else str(sess.get("model") or "?"))

    def _check_mute_slots(self) -> None:
        """Tell once when a single running slot stops answering."""
        now = time.time()
        for slot, sess in self.data["sessions"].items():
            seen = max(self._slot_seen.get(slot, 0), sess.get("started", 0), self.last_connected_at or 0)
            if not self.connected or self.plug.is_off or slot in self._mute_sent or now - seen < LOST_NOTIFY_S:
                continue
            self._mute_sent.add(slot)
            mins = int((now - seen) // 60)
            label = self._run_label(sess)
            bid = self._banner("error", f"Schacht {slot + 1} ({label}) antwortet seit {mins} min nicht. "
                                        "Die angezeigten Werte sind veraltet, bitte am Lader prüfen.")
            self._send(f"Schacht {slot + 1}: Keine Antwort", f"{label} · Seit {mins} min keine Werte. Bitte am Lader prüfen.",
                       self.data["settings"]["notify_targets"], tag=self._error_tag(bid))

    def _check_lost(self) -> None:
        """Tell once when the charger stays out of reach during a run."""
        if self.connected and self._lost_sent:
            self.plug.drop_lost_offers()
        if self.connected or not self.data["sessions"] or self.plug.is_off or self.plug.switching_off:
            self._lost_since = None
            self._lost_sent = False
            return
        now = time.time()
        if self._lost_since is None:
            self._lost_since = now
        elif not self._lost_sent and now - self._lost_since >= LOST_NOTIFY_S:
            self._lost_sent = True
            slots = sorted(self.data["sessions"])
            mins = int((now - self._lost_since) // 60)
            bid = self._banner(
                "error",
                f"Seit {mins} min keine Verbindung zum Ladegerät, {_slots_text(slots, 'lief', 'liefen')} noch. "
                "Ist der Bluetooth-Proxy erreichbar?",
            )
            actions = self.plug.offer("lost")
            self._link_offer(actions, bid)
            self.send_plain(
                "Ladegerät nicht erreichbar",
                f"Seit {mins} min · {_slots_text(slots, 'lief', 'liefen')} noch.",
                actions,
                "Ausschalten: lange drücken" if actions else None,
                tag=self._error_tag(bid),
            )

    @callback
    def power_lost(self) -> None:
        """The plug cut the power: running sessions cannot finish any more."""
        for slot, sess in list(self.data["sessions"].items()):
            self.data["sessions"].pop(slot, None)
            if not sess.get("seen_working"):
                continue
            self._record_end(slot, sess, "aborted", "Strom an der Steckdose abgeschaltet")
        # the last readings are from before the power cut
        self.statuses.clear()
        self._save()
        self._notify_listeners()

    async def flush(self) -> None:
        """Write everything now, e.g. before the plug cuts the power."""
        try:
            if self._archive:
                await self._archive.flush()
            else:
                await self._curves_store.async_save(self._legacy_curves)
        finally:
            # Even a failed curve write must preserve sessions and retry data.
            await self._save_main()

    async def _save_main(self):
        if self._flushed:
            return  # unloaded: a new instance owns the file now
        if self._shared:
            await self.hub.save_now()
            return
        payload = deepcopy(self._payload())
        await self._store.async_save(payload)
        # Read through a fresh Store, not a pending delayed save in memory.
        disk = await Store(self.hass, STORAGE_VERSION, self._store.key).async_load()
        if disk != payload:
            raise HomeAssistantError("Speichern fehlgeschlagen. Speicherplatz und Schreibrechte prüfen.")

    def _queue_curves(self):
        if not self._archive:
            self._curves_store.async_delay_save(lambda: self._legacy_curves, 10)
        elif not self._curve_task or self._curve_task.done():
            self._curve_task = self.hass.async_create_task(self._write_curves())

    async def _write_curves(self):
        try:
            while self._archive.state["pending"] or self._archive.state["removed"]:
                await self._archive.flush()
        except Exception:
            _LOGGER.exception("Kurven konnten nicht gespeichert werden. Speicherplatz prüfen.")
        finally:
            if not self.closed:
                self._save()

    async def export_curves(self):
        return await self._archive.export() if self._archive else self._legacy_curves

    @callback
    def _on_disconnect(self) -> None:
        self.device.clear()
        if not self._stopping and not self.plug.is_off and not self.plug.switching_off:
            self.disconnect_count += 1
            self.last_disconnect_at = time.time()
        self._wake.set()
        self._notify_listeners()

    # ------------------------------------------------------------ listeners

    @callback
    def add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(cb)

        def remove() -> None:
            if cb in self._listeners:
                self._listeners.remove(cb)

        return remove

    @callback
    def _notify_listeners(self) -> None:
        if self._running:
            self.care.changed()
        for cb in list(self._listeners):
            try:
                cb()
            except Exception:  # noqa: BLE001
                _LOGGER.exception("listener failed")

    @property
    def connected(self) -> bool:
        """Linked and answering. A silent link does not count (M1, 1.7.2)."""
        return self.client.connected and self._silent < SILENT_LIMIT

    def note_signal(self) -> dict[str, Any]:
        """Signal strength of the last advertisement, kept for the diagnostics."""
        if self.read_signal and (signal := self.read_signal()):
            self.last_signal = signal
        return self.last_signal

    # ------------------------------------------------------------ poll loop

    async def _run(self) -> None:
        while not self._stopping:
            if self.plug.is_off:
                # switched off at the plug: nothing to reach, nothing to report
                if self.client.connected:
                    await self.client.disconnect()
                self.last_error = None
                self._notify_listeners()
                self._wake.clear()
                try:
                    await asyncio.wait_for(self._wake.wait(), 60)
                except TimeoutError:
                    pass
                continue
            try:
                if not self.client.connected:
                    self.note_signal()
                    await self.client.connect()
                    self.last_connected_at = time.time()
                    self.last_error = None
                    try:
                        self.version = await self.client.get_version()
                    except TimeoutError:
                        pass
                    try:
                        self.basic = await self.client.get_basic()
                    except TimeoutError:
                        pass
                await self.poll_once()
                delay = 0.1 if self._hurry else POLL_INTERVAL_S
                self._hurry = False
            except (ChargerNotConnected, TimeoutError, Exception) as err:  # noqa: BLE001
                if not isinstance(err, (ChargerNotConnected, TimeoutError)):
                    _LOGGER.debug("Poll error", exc_info=True)
                # Never store raw exception text in the downloadable diagnostics.
                if isinstance(err, TimeoutError):
                    reason = "Zeitüberschreitung"
                elif isinstance(err, ChargerNotConnected):
                    reason = "Lader nicht erreichbar"
                else:
                    reason = "Kommunikation mit dem Lader fehlgeschlagen"
                self.diagnostic_events.append((time.time(), reason, None))
                self.last_error = str(err) or err.__class__.__name__
                if isinstance(err, TimeoutError):
                    self._silent += 1
                if isinstance(err, TimeoutError) and self.client.connected and self._silent < SILENT_LIMIT:
                    delay = POLL_INTERVAL_S
                else:
                    await self.client.disconnect()
                    delay = RECONNECT_DELAY_S
                self._notify_listeners()
            try:
                self._check_lost()
                self._check_mute_slots()
            except Exception:  # noqa: BLE001 - a failed notice must never end the monitoring
                _LOGGER.exception("Checking for lost slots failed")
            self._wake.clear()
            try:
                await asyncio.wait_for(self._wake.wait(), delay)
            except TimeoutError:
                pass

    async def _stop_slot(self, slot: int, expect: dict[str, Any] | None = None) -> bool:
        """Send STOP and read the slot back; True once it no longer runs.

        STOP is written without acknowledgement, so it can get lost on the
        Bluetooth link or a proxy. Only a status read proves it arrived.
        """
        if self.plug.is_off:
            return True  # no power, nothing runs
        for _ in range(3):
            if expect is not None and (self.data["sessions"].get(slot) is not expect or self._start_lock.locked()):
                return False  # retry from the poll loop, but never against a new run
            try:
                await self.client.stop(1 << slot)
                await asyncio.sleep(STOP_CHECK_S)
                st = await self.client.get_status(slot)
            except Exception:  # noqa: BLE001
                _LOGGER.warning("Stop for slot %s not confirmed", slot + 1, exc_info=True)
                continue
            self.statuses[slot] = st
            if not st.is_working:
                return True
        return False

    async def poll_once(self) -> None:
        for slot, sess in list(self.data["sessions"].items()):
            if not sess.get("stop_pending") or self._start_lock.locked():
                continue
            if await self._stop_slot(slot, expect=sess) and self.data["sessions"].get(slot) is sess:
                self.data["sessions"].pop(slot, None)
                if sess.get("seen_working"):
                    self._record_end(slot, sess, "stopped")
                self._banner("info", f"Schacht {slot + 1} ({self._run_label(sess)}): "
                                     "Vorgemerkter Stopp ausgeführt.")
                _LOGGER.info("Pending stop for slot %s confirmed", slot + 1)
                self._save()
        failed: list[TimeoutError] = []
        for slot in SLOTS:
            try:
                st = await self.client.get_status(slot)
            except TimeoutError as err:
                failed.append(err)
                continue  # one mute slot must not hide the others
            self._silent = 0  # any answer proves the link works
            self._slot_seen[slot] = time.time()
            self._mute_sent.discard(slot)
            prev = self.statuses.get(slot)
            self.statuses[slot] = st
            self.last_reading_at = time.time()
            if st.is_error and (prev is None or prev.status != st.status):
                reason = p.ERROR_TEXT_DE.get(st.status_text, "Unbekannter Gerätefehler")
                self.diagnostic_events.append((self.last_reading_at, reason, slot + 1))
            self._track(slot, prev, st)
        if failed:
            self._notify_listeners()
            raise failed[0]
        self.predictor.update()
        self.poll_seq += 1
        self.plug.check()
        self._notify_listeners()

    # ------------------------------------------------------------ sessions

    def active_cells(self) -> dict[str, int]:
        return {
            s["cell"]: slot
            for slot, s in self.data["sessions"].items()
            if s.get("cell")
        }

    def busy_cells(self) -> dict[str, int]:
        """Like active_cells, for all chargers."""
        return {code: slot for code, (_, slot) in self.hub.busy(apart=self).items()} | self.active_cells()

    @staticmethod
    def _track_discharge(sess: dict[str, Any], st: p.SlotStatus, now: float, gap: float) -> None:
        """Test, cycle and break-in: keep the amount of the last full discharge.

        It counts if a charge came before it in this run, so the cell was
        full, and if its end was seen. The first discharge of "D>C>D" only
        empties an unknown remainder.
        """
        if st.status == p.STATUS_CHARGE:
            run = sess.setdefault("chg_run", {"since": now, "seen": 0})
            run["seen"] += 1
            # like below: a single wrong reading is no charge
            if run["seen"] > 1 and now - run["since"] >= MIN_STEP_S:
                sess["chg_seen"] = True
        else:
            sess.pop("chg_run", None)
        if st.status == p.STATUS_DISCHARGE:
            # a full cell may end the first charge at once, before it is seen
            charged_first = r.program_steps(sess["action"], sess.get("params") or {})[0] == "C"
            phase = sess.get("dis_phase")
            back = sess.pop("dis_back", None)
            if not phase and back and gap <= MAX_GAP_S and st.capacity_mah >= back["mah"]:
                # one wrong reading in the middle: the same discharge goes on
                sess["dis_last"] = back.pop("prev")
                sess.pop("dis_complete", None)
                phase = sess["dis_phase"] = back
            if not phase:
                phase = sess["dis_phase"] = {"since": now, "seen": 0,
                                             "full": bool(sess.get("chg_seen")) or charged_first}
            # The counter only grows. A higher value before is the one of the
            # step before, still shown when the discharge began.
            phase["mah"] = st.capacity_mah
            phase["seen"] += 1
            return
        back = sess.get("dis_back")
        if back and st.status == p.STATUS_CHARGE and st.capacity_mah < back["mah"]:
            sess.pop("dis_back")  # the next charge has really begun
        phase = sess.pop("dis_phase", None)
        # a single stray reading between two steps is no discharge
        if (phase and phase["full"] and phase["seen"] > 1 and gap <= MAX_GAP_S
                and now - phase["since"] >= MIN_STEP_S):
            sess["dis_back"] = {**phase, "prev": sess.get("dis_last")}
            sess["dis_last"] = phase["mah"]

    def _track(self, slot: int, prev: p.SlotStatus | None, st: p.SlotStatus) -> None:
        """Follow a running session. Survives HA restarts: the session and
        its counters are stored, and gaps in the readings are noted so that
        a capacity test is only counted if its discharge end was seen."""
        sess = self.data["sessions"].get(slot)
        if not (st.occupied and (st.status == p.STATUS_DONE or st.is_error)):
            self._last_runs.pop(slot, None)
        if not sess or sess.get("stop_pending"):
            return
        now = _now()
        if sess.get("unverified") and st.is_working and not self._start_lock.locked():
            # Home Assistant went down before the start was checked, or the
            # discharge current was still rising: do it now
            reason, settled = self._late_check(sess, st)
            if reason:
                self._stop_mismatch(slot, sess, reason)
                return
            if settled:
                sess.pop("unverified")
                sess.pop("late_reads", None)
                self._save()
        # Only with the number that was sent: a program started by hand at the
        # charger meanwhile is not ours to stop. Without it the run is from
        # 2.0.0b2 or older, which sent the plain number for NiZn as well.
        mode = (sess.get("params") or {}).get("mode")
        same = st.mode_code == sess.get("mode_code", mode) if st.mode_code is not None else st.mode == mode
        wrong = mode is not None and same and p.wrong_direction(mode, st.status)
        if wrong and not self._start_lock.locked():
            if sess.get("wrong_way"):  # twice in a row: no stray reading
                self._stop_mismatch(slot, sess, wrong)
                return
            sess["wrong_way"] = True
        else:
            sess.pop("wrong_way", None)
        if not sess.get("seen_working") and not st.is_working:
            # Not running yet: an error or DONE now is the previous run's
            # status. Verification after START decides; drop a session
            # that never got going.
            if now - sess.get("started", now) > START_TIMEOUT_S and not self._start_lock.locked():
                _LOGGER.warning("Slot %s never started, session dropped", slot + 1)
                self.data["sessions"].pop(slot, None)
                self._save()
            return
        gap = now - sess.get("last_seen", now)
        last = sess.get("last_status")
        if gap > MAX_GAP_S:
            sess["gaps"] = int(sess.get("gaps", 0)) + 1
        if sess.get("action") in (r.ACTION_TEST, *r.MEASURING_ACTIONS):
            self._track_discharge(sess, st, now, gap)
        if last == p.STATUS_DISCHARGE and st.status != p.STATUS_DISCHARGE:
            # discharge phase ended: only trust the counter if we saw the end
            if gap <= MAX_GAP_S:
                sess["dis_complete"] = True
            else:
                sess["dis_gap"] = True
        if st.status == p.STATUS_CHARGE:
            sess["max_chg"] = max(sess.get("max_chg", 0), st.capacity_mah)
            sess["seen_working"] = True
        elif st.status == p.STATUS_DISCHARGE:
            if sess.get("action") in (r.ACTION_TEST, *r.MEASURING_ACTIONS):
                sess.setdefault("discharge_temp_c", st.temp_c)
            sess["max_dis"] = max(sess.get("max_dis", 0), st.capacity_mah)
            sess["seen_working"] = True
        elif st.status == p.STATUS_PAUSE:
            sess["seen_working"] = True
        if st.ir_mohm:
            sess["ir"] = st.ir_mohm
        changed = last != st.status
        if changed:
            sess["phase_since"] = now
            cv = sess.pop("cv_since", None)
            if cv:  # charge phase ended: remember how long its CV part took
                sess["cv_last_min"] = round((now - cv) / 60, 1)
        self._mark_cv(sess, st, now)
        self._log_sample(sess, st, now, force=changed)
        sess["last_seen"] = now
        sess["last_status"] = st.status
        if st.is_error:
            self._finish(slot, sess, st, error=True)
            return
        if st.status == p.STATUS_DONE and sess.get("seen_working"):
            self._finish(slot, sess, st, error=False)
            return
        if not st.occupied and sess.get("seen_working"):
            self._finish(slot, sess, st, error=False, aborted=True)
            return
        if (
            st.status == p.STATUS_STANDBY
            and sess.get("seen_working")
            and now - sess.get("started", 0) > 30
        ):
            # stopped on the device or via HA
            self._finish(slot, sess, st, error=False, aborted=True)
            return
        # keep counters on disk so a restart loses at most a few minutes
        if changed or now - sess.get("saved", 0) > SESSION_SAVE_S:
            sess["saved"] = now
            self._save()

    def _late_check(self, sess: dict[str, Any], st: p.SlotStatus) -> tuple[str | None, bool]:
        """Does the slot run the program of the session? (reason to stop, settled)

        A low current is no fault here, the run may already be in its last
        phase. But it may also still ramp up, so it is watched for a while.
        """
        params, model = sess.get("params") or {}, r.MODELS[sess["model"]]
        lo, hi = r.start_window(model, self.data["rules"], running=True)
        if st.chem != params.get("chem", st.chem) or st.mode != params.get("mode", st.mode):
            return "Lader hat das Programm nicht übernommen", True
        if p.wrong_direction(params.get("mode", st.mode), st.status):
            return None, False  # _track stops it when a second reading says so
        discharging = st.status == p.STATUS_DISCHARGE
        # a discharge may rightly end below the window of a charge
        if st.voltage_mv > hi or (st.voltage_mv < lo and not discharging):
            return r.voltage_reason(st.voltage_mv, model), True
        if st.status == p.STATUS_PAUSE:
            return None, False  # no current to compare yet
        want = params.get("discharge_ma" if discharging else "charge_ma")
        storage_mv = int(params.get("charge_cut_mv") or 0) if sess.get("action") == r.ACTION_STORAGE else 0
        verdict = _current_verdict(model.chemistry, st, int(want), False, storage_mv) if want else "ok"
        if verdict == "high":
            return f"Lader hat das Profil nicht übernommen: {st.current_ma} mA statt {want} mA", True
        sess["late_reads"] = int(sess.get("late_reads", 0)) + 1
        if (verdict == "wait" and discharging and sess["late_reads"] >= LATE_READS
                and st.voltage_mv > (storage_mv or int(params.get("discharge_cut_mv") or 0)) + DISCHARGE_END_MV):
            return f"Lader hat das Profil nicht übernommen: {st.current_ma} mA statt {want} mA", True
        # a discharge rises slowly, it may pass the right current on its way up
        return None, (verdict == "ok" and not discharging) or sess["late_reads"] >= LATE_READS

    def _stop_mismatch(self, slot: int, sess: dict[str, Any], reason: str) -> None:
        """Wrong program found after a restart: stop it (the poll loop repeats
        the stop until the charger confirms) and say so."""
        sess["stop_pending"] = True
        self._save()
        label = self._run_label(sess)
        bid = self._banner("error", f"Schacht {slot + 1} ({label}): {reason}. Wird gestoppt, bitte am Lader prüfen.")
        self._send(f"Schacht {slot + 1}: Wird gestoppt", f"{label} · {reason}. Bitte am Lader prüfen.", self.data["settings"]["notify_targets"],
                   tag=self._error_tag(bid))
        self._hurry = True  # stop in the next moment, not after the usual pause

    def _mark_cv(self, sess: dict[str, Any], st: p.SlotStatus, now: float) -> None:
        """Note when a Li-Ion charge enters the constant voltage phase."""
        m = r.MODELS.get(sess.get("model"))
        params = sess.get("params") or {}
        if not m or m.family != r.FAMILY_LI or st.status != p.STATUS_CHARGE or sess.get("cv_since"):
            return
        cut = int(params.get("charge_cut_mv") or 4200)
        if st.voltage_mv >= cut - 20 and st.current_ma < int(params.get("charge_ma") or 0) * 0.9:
            sess["cv_since"] = now

    def _keep_curve(self, code: str, kind: str, sess: dict[str, Any], cell: dict[str, Any], now: float) -> None:
        """Store the measured curve of a finished run for this cell.

        The second charge of a capacity test starts from empty, so it shows
        which voltage belongs to which charged amount for this very cell.
        Keep both endpoints and at most CURVE_POINTS samples per run.
        """
        log = sess.get("log") or []
        if len(log) < 10:
            return
        slim = log[:] if len(log) <= CURVE_POINTS else [
            log[i * (len(log) - 1) // (CURVE_POINTS - 1)] for i in range(CURVE_POINTS)
        ]
        params = sess.get("params") or {}
        run = {
            "ts": int(now),
            "action": sess["action"],
            "capacity_mah": int(cell.get("capacity_mah") or 0),
            "charge_ma": params.get("charge_ma"),
            "discharge_ma": params.get("discharge_ma"),
            "ir": sess.get("ir"),
            "cv_min": sess.get("cv_last_min"),
            "log": slim,  # [seconds since start, mV, mA, mAh, status]
        }
        if self._archive:
            self._archive.append(code, kind, run)
        else:
            runs = self._legacy_curves.setdefault(code, {}).setdefault(kind, [])
            runs.append(run)
            del runs[:-2]
        for m in self.hub.managers or [self]:
            m.predictor.invalidate(cell["model"])
        self._queue_curves()

    def forecast(self, slot: int) -> dict[str, Any] | None:
        """Expected end of the run in a slot, rounded so it does not jump."""
        sess = self.data["sessions"].get(slot)
        st = self.statuses.get(slot)
        if not sess or not st or not st.is_working or sess.get("stop_pending"):
            return None
        m = r.MODELS.get(sess.get("model"))
        if not m:
            return None
        params = sess.get("params") or {}
        cell = self.data["cells"].get(sess.get("cell") or "")
        cap = int(cell["capacity_mah"]) if cell else int(
            (params.get("capacity_mah") or m.default_mah) / self.data["rules"]["capacity_cut_factor"]
        )
        now = _now()
        res = r.forecast_minutes(
            # the Li-Ion voltage curve fits 4.2 V cells only; other chemistries
            # get the upper bound from empty to the capacity cut
            r.FAMILY_LI if r.chemistry_of(m).ocv else r.FAMILY_NI, sess["action"], params, cap, st.status, st.voltage_mv, st.current_ma,
            st.capacity_mah, st.ir_mohm, sess, cell, now,
        )
        if res is None:
            return None
        minutes, kind = res
        step = 5 * 60 if minutes < 60 else 15 * 60
        ts = now + minutes * 60
        ts = (int(ts) // step + 1) * step  # round up to 5 or 15 minutes
        finish = {"ts": ts, "kind": kind}
        prediction = self.predictor.results.get(slot)
        if prediction and prediction[0] is sess and st.status == p.STATUS_CHARGE:
            estimate = prediction[2]
            if estimate and now < estimate < ts:
                rounded = int((estimate + 150) // 300) * 300
                if now < rounded < ts:
                    finish["approx_ts"] = rounded
        return finish

    def _log_sample(self, sess: dict[str, Any], st: p.SlotStatus, now: float, *, force: bool) -> None:
        if not st.is_working and st.status != p.STATUS_DONE:
            return
        log = sess.setdefault("log", [])
        step = LOG_EVERY_S * sess.get("log_scale", 1)
        if log and not force and now - sess.get("log_ts", 0) < step:
            return
        sess["log_ts"] = now
        t = max(0, round(now - sess.get("started", now)))
        log.append([t, st.voltage_mv, abs(st.current_ma), st.capacity_mah, st.status])
        if len(log) > LOG_MAX:
            sess["log"] = log[::2] if len(log) % 2 else log[::2] + [log[-1]]
            sess["log_scale"] = sess.get("log_scale", 1) * 2

    @staticmethod
    def _run_view(sess: dict[str, Any]) -> dict[str, Any]:
        model = r.MODELS.get(sess.get("model"))
        return {
            "cell": sess.get("cell"),
            "model_label": model.label if model else "",
            "action_label": sess.get("label") or r.ACTION_LABEL.get(sess["action"], sess["action"]),
        }

    def _keep_log(self, slot: int, sess: dict[str, Any] | None) -> None:
        if sess and sess.get("log"):
            self.last_logs[slot] = self._log_view(sess)

    def _log_view(self, sess: dict[str, Any]) -> dict[str, Any]:
        params = sess.get("params", {})
        cap = params.get("capacity_mah")
        return {
            "log": sess.get("log", []),
            "capacity_mah": int(cap / self.data["rules"]["capacity_cut_factor"]) if cap else None,
            "action_label": sess.get("label") or r.ACTION_LABEL.get(sess["action"], sess["action"]),
            "cell": sess.get("cell"),
            "started": sess.get("started"),
        }

    def logs(self, selected: int | None = None) -> dict[int, dict[str, Any]]:
        """Own samples of every slot: running sessions, else the last run."""
        out = {}
        for slot in SLOTS if selected is None else (selected,):
            sess = self.data["sessions"].get(slot)
            v = self._log_view(sess) if sess else self.last_logs.get(slot)
            if v and v.get("log"):
                out[slot] = v
        return out

    def _finish(
        self,
        slot: int,
        sess: dict[str, Any],
        st: p.SlotStatus,
        *,
        error: bool,
        aborted: bool = False,
    ) -> None:
        self.data["sessions"].pop(slot, None)
        if self._start_lock.locked():
            self._ended[slot] = ("error" if error else "aborted" if aborted else "done",
                                 p.ERROR_TEXT_DE.get(st.status_text, p.ERROR_TEXT_DE["error"]) if error else "")
        self._log_sample(sess, st, _now(), force=True)
        self._keep_log(slot, sess)
        if not aborted:
            self._last_runs[slot] = self._run_view(sess)
        now = time.time()
        action = sess["action"]
        code = sess.get("cell")
        model = r.MODELS.get(sess.get("model"))
        is_li = bool(model and model.family == r.FAMILY_LI)
        result = "error" if error else ("aborted" if aborted else "done")
        discharged: int | None = None
        test_ok = False
        estimated = False
        charged = sess.get("max_chg") or (st.capacity_mah if st.status == p.STATUS_DONE else 0)
        if not sess.get("max_chg") and (action == r.ACTION_DISCHARGE or (action == r.ACTION_STORAGE and sess.get("max_dis"))):
            charged = 0  # the counter shows what was taken out
        if action == r.ACTION_STORAGE:
            discharged = sess.get("max_dis")
        if action in (r.ACTION_DISCHARGE, r.ACTION_CYCLE, r.ACTION_BREAKIN):
            discharged = sess.get("max_dis")
            if action in r.MEASURING_ACTIONS and result == "done" and sess.get("dis_last"):
                discharged, test_ok = sess["dis_last"], True  # decision 23.12.2026
        if action == r.ACTION_TEST:
            # the largest value may be the old counter of the charge before (#96)
            discharged = sess.get("dis_last") or sess.get("max_dis")
            if result == "done" and discharged and sess.get("dis_complete"):
                test_ok = True
            elif result == "done" and is_li and st.capacity_mah:
                # end of discharge missed: for Li-Ion the final recharge is
                # within a few percent of the capacity, so use it as estimate
                discharged, test_ok, estimated = st.capacity_mah, True, True
        ir = sess.get("ir")
        entry = {
            "ts": now,
            "slot": slot,
            "action": action,
            **({"label": sess["label"]} if sess.get("label") and sess["label"] != r.ACTION_LABEL.get(action) else {}),
            "result": result,
            "charged_mah": charged,
            "discharged_mah": discharged,
            "ir": ir,
            "duration_s": int(now - sess.get("started", now)),
            "error": st.status_text if error else None,
            "gaps": int(sess.get("gaps", 0)),
            **self._energy(sess),
        }
        if estimated:
            entry["note"] = "Ende der Entladung verpasst, Kapazität aus der letzten Ladung geschätzt"
        missed = result == "done" and not test_ok and r.measures(action, sess.get("params") or {})
        if missed:
            entry["note"] = "Kapazität nicht sicher gemessen: Home Assistant hat das Ende der Entladung nicht mitbekommen"
        cell = self.data["cells"].get(code) if code else None
        if cell is None and not code and result == "done":
            counts = self.data["unlabeled_stats"].setdefault("counts", {})
            counts[action] = int(counts.get(action, 0)) + 1
        if cell is not None:
            self._save_result(cell, entry)
            if result == "done":
                self._health_cache.pop(cell["model"], None)
                cycles = r.charge_cycles(
                    action, sess.get("params") or {}, int(charged or 0),
                    int(cell.get("nominal_mah") or cell.get("capacity_mah") or 0))
                cell["cycles"] = int(cell.get("cycles", 0)) + cycles
                emptied = r.ends_empty(action, sess.get("params") or {})
                if not emptied:
                    cell["last_charge_ts"] = now
                # a run that leaves the cell empty does not settle the storage hint
                kinds = (() if emptied else ("idle",)) + (("test",) if test_ok else ())
                for kind in kinds:
                    self.data["care"].get("later", {}).pop(f"{kind}:{code}", None)
                    self.data["reminder_sent"].pop(f"{kind}:{code}", None)
                # learn how long the constant voltage phase takes for this cell
                tail = sess.get("cv_last_min")
                if tail and action in (r.ACTION_CHARGE, r.ACTION_FAST, r.ACTION_TURBO):
                    if 1 <= tail <= 240 and not sess.get("gaps"):
                        tails = cell.setdefault("cv_tail_min", [])
                        tails.append(tail)
                        del tails[:-5]
                if ir:
                    if "ir_ts" not in cell:
                        cell["ir_ts"] = [None] * len(cell.get("ir", []))
                    cell.setdefault("ir", []).append(ir)
                    cell["ir_ts"].append(now)
                if test_ok:
                    test = {"ts": now, "mah": discharged}
                    if conditions := health.conditions(sess):
                        test["conditions"] = conditions
                    if estimated:
                        test["estimated"] = True
                    if action != r.ACTION_TEST:
                        test["source"] = action
                    cell.setdefault("tests", []).append(test)
                    cell["charges_since_test"] = 0
                    if action == r.ACTION_TEST:  # long programs would push out the useful curves
                        self._keep_curve(code, "tests", sess, cell, now)
                elif action not in (r.ACTION_TEST, r.ACTION_DISCHARGE, r.ACTION_BREAKIN):
                    nominal = int(cell.get("nominal_mah") or cell.get("capacity_mah") or 0)
                    # short top-ups count for neither (decision 23.12.2026)
                    if cycles or int(charged or 0) >= r.CYCLE_COUNT_SHARE * max(1, nominal):
                        cell["charges_since_test"] = int(cell.get("charges_since_test", 0)) + 1
                    if action in (r.ACTION_CHARGE, r.ACTION_FAST, r.ACTION_TURBO):
                        self._keep_curve(code, "charges", sess, cell, now)
        self._save()
        auto_off = self.plug.run_ended(result)

        label = code or (model.label if model else "Akku")
        if aborted:
            self._notify_listeners()
            return
        if error:
            reason = p.ERROR_TEXT_DE.get(st.status_text, p.ERROR_TEXT_DE["error"])
            msg = f"Schacht {slot + 1} ({label}): {reason}."
            bid = self._banner("error", msg)
            self.hass.bus.async_fire(
                EVENT_SLOT_ERROR,
                {"entry_id": self.entry_id, "slot": slot + 1, "cell": code, "error": st.status_text},
            )
            # push: slot and error in the title, the rest short
            body, actions, hint = label, None, None
            if self.plug.switch:
                running = sorted(self.data["sessions"])
                if running:
                    body += f" · {_slots_text(running, 'lädt', 'laden')} noch."
                    hint = "Ausschalten: lange drücken"
                elif auto_off:
                    body += f" · {self._auto_off_short()}."
                    hint = "Sofort: lange drücken"
                else:
                    hint = "Ausschalten: lange drücken"
                actions = self.plug.offer()
                self._link_offer(actions, bid)
            self._send(f"Schacht {slot + 1}: {reason}", body, self.data["settings"]["notify_targets"], actions, hint,
                       tag=self._error_tag(bid))
            self._notify_listeners()
            return

        # short: the numbers are in the history of the cell
        title = "Akku fertig"
        msg = f"Schacht {slot + 1} ({label}) ist fertig."
        if missed or test_ok:
            if test_ok:
                parts = []
                if cell is not None:
                    h = self._health(code, cell)
                    if h["health_pct"] is not None:
                        parts.append(f"{h['health_pct']} %" + (" (geschätzt)" if estimated else ""))
                    if self._is_weak(code, cell):
                        parts.append("schwach")
                if parts:
                    msg += f" Test: {', '.join(parts)}."
            else:
                msg += (" Kapazität nicht sicher gemessen, bitte Test wiederholen." if action == r.ACTION_TEST
                        else " Kapazität nicht sicher gemessen.")
        if auto_off:
            msg += self._auto_off_text()
        actions = None
        bid = self._banner("done", msg)
        self.hass.bus.async_fire(
            EVENT_SLOT_FINISHED,
            {
                "entry_id": self.entry_id,
                "slot": slot + 1,
                "cell": code,
                "action": action,
                "charged_mah": charged,
                "discharged_mah": discharged,
                "estimated": estimated,
            },
        )
        # the tag lets the push go away when the banner is deleted (decision 18.12.2026)
        self._send(title, msg, self.data["settings"]["notify_targets"], actions, tag=self._done_tag(bid))
        self._notify_listeners()

    # ------------------------------------------------------------ notifications

    def _banner(self, kind: str, text: str) -> int:
        self._banner_seq += 1
        b = {"id": self._banner_seq, "kind": kind, "text": text, "ts": time.time()}
        if kind == "error":
            errors = self.data["errors"]
            errors.append(b)
            dropped = [old["id"] for old in errors[:-20]]
            del errors[:-20]
            self.data["error_seq"] = self._banner_seq
            self._save()
            for old_id in dropped:
                self._clear_error_elsewhere(old_id)
            self._mirror_error(b)
        else:
            self.banners.append(b)
            del self.banners[:-10]  # dropped silently: their pushes stay on the phones
            # numbers stay unique across restarts, so an old push tag is never reused
            self.data["error_seq"] = self._banner_seq
            self._save()
        return b["id"]

    # Error banners also live in the HA notifications (bell) and as phone
    # pushes. Confirming one place clears the others (decision 18.12.2026).
    # The tag carries the config entry: every charger counts from 1, and so does
    # a charger set up again (#80). iOS allows 64 bytes, this stays below 60.
    def _tag(self, kind: str, banner_id: int | str = "") -> str:
        return f"{DOMAIN}_{self.entry_id}_{kind}_{banner_id}"

    def _done_tag(self, banner_id: int) -> str:
        return self._tag("done", banner_id)

    def _dismiss_bell(self, tag: str) -> None:
        try:
            from homeassistant.components import persistent_notification

            persistent_notification.async_dismiss(self.hass, tag)
        except Exception:  # noqa: BLE001
            _LOGGER.debug("dismiss failed", exc_info=True)

    def _clear_push(self, tag: str, group: str = "notify_targets") -> None:
        for target in self.data["settings"][group]:
            svc = target.removeprefix("notify.")
            if svc.startswith("mobile_app_") and self.hass.services.has_service("notify", svc):
                self.hass.async_create_task(self.hass.services.async_call(
                    "notify", svc, {"message": "clear_notification", "data": {"tag": tag}}, blocking=False))

    def _error_tag(self, banner_id: int) -> str:
        return self._tag("error", banner_id)

    def _mirror_error(self, b: dict[str, Any]) -> None:
        try:
            from homeassistant.components import persistent_notification

            persistent_notification.async_create(
                self.hass, self.t.msg(b["text"]),
                title=self.t("{name}: Fehler", name=self.name) if self.is_one_of_many else self.t("SkyRC MC3000: Fehler"),
                notification_id=self._error_tag(b["id"]),
            )
        except Exception:  # noqa: BLE001 - the banner stays the source
            _LOGGER.debug("error notification failed", exc_info=True)

    def _clear_error_elsewhere(self, banner_id: int, skip: str | None = None) -> None:
        tag = self._error_tag(banner_id)
        if skip != "bell":
            self._dismiss_bell(tag)
        if skip != "push":
            self._clear_push(tag)

    def _link_offer(self, actions: list[dict[str, str]] | None, banner_id: int) -> None:
        """Remember the push buttons of an error, stored so they still work after a restart."""
        for b in self.data["errors"]:
            if b["id"] == banner_id and actions:
                b["offers"] = [a["action"] for a in actions]
                self._save()

    def _start_error_sync(self) -> None:
        def _from_tag(tag: Any) -> int | None:
            for prefix in (self._tag("error"), self._tag("done")):
                number = str(tag or "").removeprefix(prefix)
                if number != str(tag or "") and number.isdecimal():
                    return int(number)
            return None  # another charger or another integration

        try:
            from homeassistant.components import persistent_notification

            @callback
            def _bell(update_type: Any, notifications: dict[str, Any]) -> None:
                if getattr(update_type, "value", update_type) != "removed":
                    return
                for nid in notifications:
                    bid = _from_tag(nid)  # done messages reach the bell via a notify target
                    if bid is not None:
                        self.dismiss_banner(bid, source="bell")

            self._error_unsubs.append(persistent_notification.async_register_callback(self.hass, _bell))
        except Exception:  # noqa: BLE001 - older HA: no bell sync
            _LOGGER.debug("bell sync unavailable", exc_info=True)

        @callback
        def _cleared(event: Any) -> None:  # Android reports swiped pushes
            bid = _from_tag(event.data.get("tag"))
            if bid is not None:
                self.dismiss_banner(bid, source="push")

        @callback
        def _action(event: Any) -> None:  # a button in the error push
            action = str(event.data.get("action") or "")
            for b in list(self.data["errors"]):
                if action and action in b.get("offers", ()):
                    self.dismiss_banner(b["id"], source="action")

        for b in self.data["errors"]:
            self._mirror_error(b)  # the bell is empty after a restart
        self._error_unsubs.append(self.hass.bus.async_listen("mobile_app_notification_cleared", _cleared))
        self._error_unsubs.append(self.hass.bus.async_listen("mobile_app_notification_action", _action))

    @callback
    def dismiss_banner(self, banner_id: int, source: str | None = None) -> None:
        done = any(b["id"] == banner_id and b["kind"] == "done" for b in self.banners)
        # removed first: the bell reports our own dismiss right away
        self.banners = [b for b in self.banners if b["id"] != banner_id]
        if done:
            # deleted in card, panel or at the bell: gone everywhere else too (decisions 18./19.12.2026)
            tag = self._done_tag(banner_id)
            if source != "bell":
                self._dismiss_bell(tag)
            self._clear_push(tag)  # also other phones after a swipe on Android
        before = len(self.data["errors"])
        self.data["errors"] = [b for b in self.data["errors"] if b["id"] != banner_id]
        if len(self.data["errors"]) != before:
            self._save()  # confirmed: no need to keep it
            self._clear_error_elsewhere(banner_id, skip="bell" if source == "bell" else None)
        self._notify_listeners()

    def _auto_off_short(self) -> str:
        mins = int(self.data["settings"]["plug_off_delay_min"])
        return f"Aus in {mins} min" if mins else "Wird ausgeschaltet"

    def _auto_off_text(self) -> str:
        mins = int(self.data["settings"]["plug_off_delay_min"])
        return " Das Ladegerät schaltet sich " + (f"in {mins} min ab." if mins else "jetzt ab.")

    def _energy(self, sess: dict[str, Any] | None) -> dict[str, Any]:
        """Energy the whole charger drew during a run, if the plug measures it."""
        start = (sess or {}).get("energy_start")
        end = self.plug.energy_wh()
        if start is None or end is None or end < start:
            return {}
        out: dict[str, Any] = {"energy_wh": round(end - start, 1)}
        if sess.get("energy_shared"):
            out["energy_shared"] = True
        return out

    def _is_android(self, svc: str) -> bool:
        """Android shows notification buttons right away, iOS only on a long press."""
        from homeassistant.util import slugify

        for entry in self.hass.config_entries.async_entries("mobile_app"):
            if f"mobile_app_{slugify(entry.data.get('device_name', ''))}" == svc:
                return str(entry.data.get("os_name", "")).lower() == "android"
        return False

    def _send(
        self,
        title: str,
        message: str,
        targets: list[str],
        actions: list[dict[str, str]] | None = None,
        hint: str | None = None,
        *, urgent: bool = True,
        tag: str | None = None,
    ) -> bool:
        queued = False
        url = self.data["settings"].get("notify_url") or "/mc3000"
        # texts are German in the code; pushes follow the system language
        title, message = self.t.msg(title), self.t.msg(message)
        if urgent and self.is_one_of_many:
            title = f"{self.name} · {title}"  # reminders concern no single charger
        if i18n.is_command(message):
            message += "."  # a battery type of that name must not control the phone
        hint = self.t.msg(hint) if hint else hint
        if actions:
            actions = [{**a, "title": self.t.msg(a["title"])} for a in actions]
        for target in targets:
            svc = target.removeprefix("notify.")
            if not self.hass.services.has_service("notify", svc):
                _LOGGER.warning("Benachrichtigungsdienst notify.%s fehlt", svc)
                continue
            call: dict[str, Any] = {"title": title, "message": message}
            if svc.startswith("mobile_app_"):
                # companion app: page to open on tap (iOS: url, Android: clickAction)
                data: dict[str, Any] = {"url": url, "clickAction": url}
                if tag:
                    data["tag"] = tag  # lets the push be removed with its banner
                if actions:
                    data["actions"] = actions
                    # errors come through focus modes; iOS shows buttons only on a long press
                    if urgent:
                        data["push"] = {"interruption-level": "time-sensitive"}
                    if hint and not self._is_android(svc):
                        sep = " " if message.endswith(".") else " · "
                        call["message"] = f"{message}{sep}{hint}"
                call["data"] = data
            elif svc == "persistent_notification" and tag:
                if tag.startswith(self._tag("error")):
                    continue  # errors are at the bell already, with their full text
                # same id at the bell, so deleting it in one place deletes it everywhere
                call["data"] = {"notification_id": tag}
            self.hass.async_create_task(
                self.hass.services.async_call("notify", svc, call, blocking=False)
            )

            queued = True
        return queued

    # ------------------------------------------------------------ start/stop

    def plan(self, requests: list[dict[str, Any]], action: str) -> list[r.SlotPlan]:
        reqs = [
            r.SlotRequest(
                slot=int(x["slot"]),
                cell=(x.get("cell") or None),
                model=(x.get("model") or None),
            )
            for x in requests
        ]
        plans = r.plan_start(
            reqs,
            action,
            self.statuses,
            self.data["cells"],
            self.active_cells(),
            self.data["rules"],
        )
        elsewhere = self.hub.busy(apart=self)
        # a slot with a session (running, or a stop still pending) is busy
        for pl in plans:
            m = r.MODELS.get(pl.model) if pl.model else None
            if pl.ok and m is not None and not self.chem_enabled(m.chemistry):
                pl.ok = False
                pl.params = None
                pl.reason = self.chem_off_reason(m)
                continue
            if pl.ok and m is not None:
                cell = self.data["cells"].get(pl.cell) if pl.cell else None
                if cell is not None and (advice := LEVEL_WARNING.get(self._level(pl.cell, cell))):
                    h = self._health(pl.cell, cell)
                    # the share only when it is the reason; a high resistance shows none
                    pct = h["health_pct"] if "capacity" in h["weak_reasons"] else None
                    pl.warnings.append(f"{pl.cell}: {advice}{f' ({pct} %)' if pct is not None else ''}.")
                warn = self._overlap_warning(pl.slot, m, pl.cell)
                if warn:
                    pl.warnings.insert(0, warn)
            if pl.ok and pl.cell and (used := elsewhere.get(pl.cell)):
                # decision 23.12.2026: never the same battery in two chargers
                pl.ok = False
                pl.params = None
                pl.reason = f"{pl.cell} läuft schon in {self.hub.name_of(used[0])}, Schacht {used[1] + 1}"
                continue
            sess = self.data["sessions"].get(pl.slot)
            if pl.ok and sess is not None:
                pl.ok = False
                pl.params = None
                pl.reason = (
                    f"Schacht {pl.slot + 1} wird noch gestoppt"
                    if sess.get("stop_pending")
                    else f"Schacht {pl.slot + 1} läuft noch"
                )
        return plans

    async def start(
        self, requests: list[dict[str, Any]], action: str, extra: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        if self.plug.locked:
            raise HomeAssistantError("NOT-AUS AKTIV. Start gesperrt.")
        revision = self.plug.emergency_revision
        if self.plug.is_off or self.plug.switching_off:
            raise HomeAssistantError("Das Ladegerät ist an der Steckdose ausgeschaltet.")
        try:
            async with self._start_lock:
                if self.plug.locked or revision != self.plug.emergency_revision:
                    raise HomeAssistantError("Notabschaltung. Start verworfen.")
                # checked again: a switch-off may have held the lock until now
                if self.plug.is_off or self.plug.switching_off:
                    raise HomeAssistantError("Das Ladegerät ist an der Steckdose ausgeschaltet.")
                self._cancelled.clear()
                self._ended.clear()
                try:
                    return await self._start(requests, action, extra)
                finally:
                    for code, mark in self._reserved.items():
                        # loaded again meanwhile, the battery may be reserved anew
                        if self.hub.starting.get(code) is mark:
                            del self.hub.starting[code]
                    self._reserved = {}
                    self._cancelled.clear()
                    self._start_trace.clear()
        finally:
            # a failed start must not swallow a planned switch-off
            self.plug.check()

    async def _start(
        self, requests: list[dict[str, Any]], action: str, extra: dict[str, Any] | None
    ) -> list[dict[str, Any]]:
        plans = self.plan(requests, action)
        # taken from here on, a start at another charger must not slip in between
        self._reserved = {pl.cell: (self.entry_id, pl.slot) for pl in plans if pl.ok and pl.cell}
        self.hub.starting.update(self._reserved)
        test_factors = {k: self.data["rules"][k] for k in ("capacity_cut_factor", "time_limit_factor")} if action in (r.ACTION_TEST, *r.MEASURING_ACTIONS) else None
        results: list[dict[str, Any]] = []
        started_mask = 0
        for pl in plans:
            res = pl.to_dict()
            results.append(res)
            if self.plug.locked:
                res.update(ok=False, reason="Notabschaltung")
                continue
            if not pl.ok or pl.params is None:
                continue
            trace = self._start_trace[pl.slot] = {
                "time": time.time(), "slot": pl.slot + 1, "action": action, "model": pl.model,
                # with the number of the program as it is sent
                "params": {**pl.params.to_dict(), "mode_code": p.mode_code(pl.params.chem, pl.params.mode)},
                "acknowledged": False, "started": None, "readings": [],
                "start_acknowledged": False, "unanswered": 0,
                "before": self._reading(self.statuses.get(pl.slot)),
            }
            try:
                ack = await self.client.write_profile(pl.slot, pl.params)
                trace["acknowledged"] = bool(ack)
            except (ChargerNotConnected, TimeoutError) as err:
                res["ok"] = False
                res["reason"] = f"Lader antwortet nicht ({err})"
                self._note_failed_start(pl.slot, "Lader antwortet nicht")
                continue
            except Exception as err:  # noqa: BLE001 - never leave a half-written start behind
                _LOGGER.exception("Profile for slot %s failed", pl.slot + 1)
                res["ok"] = False
                res["reason"] = f"Programm konnte nicht geschrieben werden ({err})"
                self._note_failed_start(pl.slot, "Programm konnte nicht geschrieben werden")
                continue
            if self.plug.locked:
                res.update(ok=False, reason="Notabschaltung")
                continue
            if ack is False:
                res["ok"] = False
                res["reason"] = "Lader hat das Programm abgelehnt"
                self._note_failed_start(pl.slot, res["reason"])
                continue
            started_mask |= 1 << pl.slot
            for other in self.data["sessions"].values():
                other["energy_shared"] = True
            self._last_runs.pop(pl.slot, None)
            self.data["sessions"][pl.slot] = {
                "cell": pl.cell or None,
                "model": pl.model,
                "action": action,
                "label": pl.label,  # own program name (F13)
                "started": time.time(),
                "unverified": True,  # until the live values were compared
                "params": pl.params.to_dict(),
                "mode_code": p.mode_code(pl.params.chem, pl.params.mode),
                **({"test_factors": test_factors} if test_factors else {}),
                "energy_start": self.plug.energy_wh(),
                "energy_shared": bool(self.data["sessions"]),
                **(extra or {}),
            }
        # stopped by the user while the profiles were written: don't start them
        for slot in list(self._cancelled):
            if started_mask & (1 << slot):
                started_mask &= ~(1 << slot)
                sess = self.data["sessions"].pop(slot, None)
                for pl, res in zip(plans, results):
                    if pl.slot == slot:
                        res["ok"] = False
                        res["reason"] = "Gestoppt, bevor der Schacht anlief"
        if started_mask:
            self.plug.cancel_off()
            await asyncio.sleep(0.3)
            if self.plug.locked:
                for pl, res in zip(plans, results):
                    if started_mask & (1 << pl.slot):
                        res.update(ok=False, reason="Notabschaltung")
                        sess = self.data["sessions"].pop(pl.slot, None)
                self._save()
                return results
            for slot, trace in self._start_trace.items():
                if started_mask & (1 << slot):
                    trace["started"] = time.time()
            self._save()  # a crash while waiting for the ack must not lose the runs
            try:
                acknowledged = await self.client.start(started_mask)
                for slot, trace in self._start_trace.items():
                    if started_mask & (1 << slot):
                        trace["start_acknowledged"] = bool(acknowledged)
            except Exception as err:  # noqa: BLE001
                # START may or may not have reached the charger: stop to be sure
                for pl, res in zip(plans, results):
                    if started_mask & (1 << pl.slot):
                        await self._abort_start(pl.slot, res, f"Startbefehl fehlgeschlagen ({err})")
                return results
            self._save()
            await self._verify_started(started_mask, plans, results)
            self._wake.set()
        return results

    async def _verify_started(
        self, mask: int, plans: list[r.SlotPlan], results: list[dict[str, Any]]
    ) -> None:
        """Check live values in the first seconds and stop on any mismatch.

        In standby the charger may report the previous run's values, and it
        can ignore a profile and run the program stored in the slot. So the
        real voltage, battery type, mode and current are checked once it runs.
        The current ramps up over about 6 s (seen on firmware 1.25).
        """
        by_slot = {pl.slot: (pl, res) for pl, res in zip(plans, results)}
        pending = {s for s in SLOTS if mask & (1 << s)}
        # The charger lowers all currents when its total power is exceeded;
        # then a low current is no sign of an ignored profile.
        total_w = sum(
            by_slot[s][0].params.charge_ma * r.chemistry_of(r.MODELS[by_slot[s][0].model]).nominal_mv * 1.1 / 1e6
            for s in pending
        )
        power_limited = total_w > POWER_LIMIT_W
        try:
            await self._verify_loop(pending, by_slot, power_limited)
        except Exception:  # noqa: BLE001 - the finally block stops what is unchecked
            _LOGGER.exception("Verification after start failed")
        finally:
            # whatever happened, nothing may keep running unchecked
            for slot in sorted(pending):
                _pl, res = by_slot[slot]
                await self._abort_start(slot, res, NOT_STARTED)

    async def _verify_loop(self, pending: set[int], by_slot: dict, power_limited: bool) -> None:
        turned: set[int] = set()  # slots that did the opposite in the last reading
        rising: set[int] = set()  # discharges, their current may still rise
        for attempt in range(VERIFY_TRIES):
            await asyncio.sleep(VERIFY_INTERVAL_S)
            last_try = attempt == VERIFY_TRIES - 1
            for slot in list(pending):
                pl, res = by_slot[slot]
                if self.plug.locked and self.plug.is_off:
                    pending.discard(slot)
                    res.update(ok=False, reason="Notabschaltung")
                    continue
                if slot not in self._cancelled and slot not in self.data["sessions"] and slot in self._ended:
                    # over within seconds, seen by the poll loop: give the real result
                    pending.discard(slot)
                    how, why = self._ended[slot]
                    if how != "done":
                        res.update(ok=False, reason=why or "Vorgang wurde am Lader beendet")
                        # "empty" or an error may be a wrong reading while it still charges
                        if not await self._stop_slot(slot):
                            self._remember_stop(slot, pl)
                        self._note_failed_start(slot, res["reason"])
                    continue
                if slot in self._cancelled or slot not in self.data["sessions"]:
                    # stopped by the user meanwhile: make sure it really stops
                    pending.discard(slot)
                    res["ok"] = False
                    res["reason"] = "Gestoppt"
                    if not await self._stop_slot(slot):
                        self._remember_stop(slot, pl)
                    continue
                try:
                    st = await self.client.get_status(slot)
                except Exception:  # noqa: BLE001 - unreachable for now, look again
                    _LOGGER.debug("Verify read of slot %s failed", slot + 1, exc_info=True)
                    if slot in self._start_trace:
                        self._start_trace[slot]["unanswered"] += 1
                    continue
                self.statuses[slot] = st
                self._trace_reading(slot, st)
                model = r.MODELS[pl.model]
                reason = None
                if st.is_error:
                    reason = p.ERROR_TEXT_DE.get(st.status_text, p.ERROR_TEXT_DE["error"])
                elif st.status == p.STATUS_DONE:
                    # A full battery ends at once. But DONE can also be the
                    # previous run's status if START was lost, so only accept
                    # it for a plain charge whose run time was reset.
                    # A battery already at the storage voltage ends at once, too.
                    at_target = (pl.action == r.ACTION_STORAGE
                                 and abs(st.voltage_mv - pl.params.charge_cut_mv) <= STORAGE_NEAR_MV)
                    if (pl.action not in (r.ACTION_CHARGE, r.ACTION_FAST, r.ACTION_TURBO) and not at_target) or st.time_s > 120:
                        if not last_try:
                            continue
                        reason = NOT_STARTED
                elif st.is_working:
                    lo, hi = r.start_window(model, self.data["rules"], running=True)
                    wrong = p.wrong_direction(pl.params.mode, st.status)
                    if not wrong:
                        turned.discard(slot)
                    if st.chem != int(pl.params.chem) or st.mode != int(pl.params.mode):
                        reason = "Lader hat das Programm nicht übernommen"
                    elif wrong:
                        if slot not in turned and not last_try:
                            turned.add(slot)  # look again: may be a stray reading
                            continue
                        reason = wrong
                    elif not lo <= st.voltage_mv <= hi:
                        reason = r.voltage_reason(st.voltage_mv, model)
                    else:
                        want = (
                            pl.params.discharge_ma
                            if st.status == p.STATUS_DISCHARGE
                            else pl.params.charge_ma
                        )
                        storage_mv = pl.params.charge_cut_mv if pl.action == r.ACTION_STORAGE else 0
                        verdict = _current_verdict(model.chemistry, st, want, power_limited, storage_mv)
                        if verdict in ("wait", "soft") and not last_try:
                            continue
                        if verdict == "soft":
                            verdict = "ok"
                        if (st.status == p.STATUS_DISCHARGE and st.current_ma > 0 and verdict in ("ok", "wait")
                                and not power_limited):  # there a low current is right
                            # A discharge ramps up more slowly than a charge: 454 of
                            # 700 mA after 14 s (#9). The poll loop keeps watching.
                            verdict = "ok"
                            rising.add(slot)
                        if verdict != "ok":
                            reason = (
                                f"Lader hat das Profil nicht übernommen: "
                                f"{st.current_ma} mA statt {want} mA"
                            )
                else:
                    if not last_try:
                        continue  # not running yet, look again
                    reason = NOT_STARTED
                pending.discard(slot)
                if (reason == NOT_STARTED and pl.action == r.ACTION_DISCHARGE
                        and 0 < st.voltage_mv <= pl.params.discharge_cut_mv + EMPTY_NEAR_MV):
                    reason = "Akku ist schon leer, Entladen nicht nötig"
                if reason:
                    await self._abort_start(slot, res, reason)
                    continue
                self._note_start(slot)
                sess = self.data["sessions"].get(slot)
                if sess is not None:
                    if slot not in rising:
                        sess.pop("unverified", None)
                    sess["seen_working"] = True
                    sess["last_seen"] = _now()
                    sess["last_status"] = st.status
            if not pending:
                break

    def _remember_stop(self, slot: int, pl: r.SlotPlan) -> None:
        """Unconfirmed stop of a run without a session: the poll loop repeats it."""
        self.data["sessions"].setdefault(slot, {
            "model": pl.model, "action": pl.action, "started": time.time(), "params": pl.params.to_dict(),
        })["stop_pending"] = True
        self._save()

    @staticmethod
    def _reading(st: p.SlotStatus | None) -> dict[str, Any] | None:
        fields = ("status", "chem", "mode", "mode_code", "count", "time_s", "voltage_mv", "current_ma", "capacity_mah")
        return {k: getattr(st, k) for k in fields} if st else None

    def _trace_reading(self, slot: int, st: p.SlotStatus) -> None:
        if trace := self._start_trace.get(slot):
            trace["readings"].append({
                "after_s": round(time.time() - (trace["started"] or trace["time"]), 1),
                **self._reading(st),
            })

    def _note_start(self, slot: int) -> None:
        """Keep the last start that worked for the diagnostics, too."""
        if trace := self._start_trace.pop(slot, None):
            self.last_start = {k: v for k, v in trace.items() if k != "model"}

    def _note_failed_start(self, slot: int, reason: str) -> None:
        """Keep the last failed start for the diagnostics, without own names.

        Exception texts can hold the Bluetooth address and stand in brackets,
        voltage reasons name the battery type.
        """
        if trace := self._start_trace.pop(slot, None):
            model = r.MODELS.get(trace.pop("model"))
            if model:
                reason = reason.replace(model.label, r.chemistry_of(model).label)
            self.failed_start = {**trace, "reason": reason.partition(" (")[0]}

    async def _abort_start(self, slot: int, res: dict[str, Any], reason: str) -> None:
        res["ok"] = False
        stopped = await self._stop_slot(slot)
        self._note_failed_start(slot, reason)  # the stop comes first
        if not stopped:
            # keep the session so the poll loop retries the stop
            sess = self.data["sessions"].get(slot)
            if sess is not None:
                sess["stop_pending"] = True
            res["reason"] = f"{reason}. Stoppen hat nicht geklappt, bitte Schacht {slot + 1} am Lader stoppen."
            self._save()
            return
        sess = self.data["sessions"].pop(slot, None)
        res["reason"] = f"{reason}. Gestoppt."
        self._save()

    async def stop(self, slot: int) -> None:
        if self._start_lock.locked():
            self._cancelled.add(slot)
        if not await self._stop_slot(slot):
            sess = self.data["sessions"].get(slot)
            if sess is None:
                # started at the charger: there is no run to remember the order for
                raise HomeAssistantError(
                    f"Schacht {slot + 1} hat das Stoppen nicht bestätigt. Bitte am Lader stoppen."
                )
            sess["stop_pending"] = True
            self._save()
            raise HomeAssistantError(
                f"Schacht {slot + 1} hat das Stoppen nicht bestätigt. Die Integration versucht es weiter, "
                "bitte im Zweifel am Lader stoppen."
            )
        sess = self.data["sessions"].pop(slot, None)
        if sess and not sess.get("seen_working"):
            # stopped before it ever ran: no history entry
            self._save()
            self._wake.set()
            return
        if sess:
            self._record_end(slot, sess, "stopped")
        self._save()
        self.plug.run_ended("stopped")
        self._notify_listeners()
        self._wake.set()

    def _save_result(self, cell: dict[str, Any], entry: dict[str, Any]) -> None:
        # Keep the existing wire format. Replace the whole record, including
        # optional fields that may be absent from the new result.
        if self._single_result:
            cell["history"] = [entry]
        else:
            history = cell.setdefault("history", [])
            history.append(entry)
            del history[:-LEGACY_HISTORY_MAX]

    def _record_end(self, slot: int, sess: dict[str, Any], result: str, note: str | None = None) -> None:
        """History entry for a run that ended without a result of its own."""
        self._keep_log(slot, sess)
        cell = self.data["cells"].get(sess["cell"]) if sess.get("cell") else None
        if cell is None:
            return
        entry = {
            "ts": time.time(),
            "slot": slot,
            "action": sess["action"],
            "result": result,
            "charged_mah": sess.get("max_chg"),
            "discharged_mah": sess.get("max_dis"),
            "ir": sess.get("ir"),
            "duration_s": int(time.time() - sess.get("started", time.time())),
            **self._energy(sess),
        }
        if note:
            entry["note"] = note
        self._save_result(cell, entry)

    async def set_beep(self, on: bool) -> None:
        if self._start_lock.locked():
            raise HomeAssistantError("Ladegerät beschäftigt.")
        async with self._start_lock:
            if not await self.device.idle():
                raise HomeAssistantError("Die Schächte müssen inaktiv sein.")
            basic = await self.client.get_basic()
            if not p.valid_basic(basic.to_dict()) or not self.device.available():
                self.basic = basic
                self._notify_listeners()
                raise HomeAssistantError("Geräteeinstellungen nicht verfügbar oder unbekannt.")
            basic.beep = on
            await self.client.set_basic(basic)
            self.basic = await self.client.get_basic()
            self._notify_listeners()
            if not p.valid_basic(self.basic.to_dict()) or self.basic != basic:
                raise HomeAssistantError("Signaltöne wurden nicht übernommen.")

    async def curve(self, slot: int) -> dict[str, Any]:
        """Device voltage curve plus our own samples (current, amount)."""
        sess = self.data["sessions"].get(slot)
        own = self._log_view(sess) if sess else self.last_logs.get(slot)
        try:
            res = await self.client.get_curve(slot)
        except (ChargerNotConnected, TimeoutError, ValueError):
            if not own:
                raise
            res = {"slot": slot, "interval_s": 0, "points_mv": []}
        return {**res, **(own or {"log": []})}

    # ------------------------------------------------------------ cells

    def _health(self, code: str, cell: dict[str, Any]) -> dict[str, Any]:
        model = cell["model"]
        tests = cell.get("tests")
        last = tests[-1] if tests else None
        group = self._health_cache.get(model)
        if group is None or code not in group or group[code]["last_test"] is not last:
            cells = {k: c for k, c in self.data["cells"].items() if c["model"] == model}
            group = {}
            for key, median in r.group_medians(cells).items():
                metrics, reasons = r.assess_health(cells[key], self.data["rules"], median)
                group[key] = dict(metrics, _median=median, weak=bool(reasons), weak_reasons=reasons,
                                  ir_type_mohm=round(median) if median else None)
            self._health_cache[model] = group
        return group[code]

    def _is_weak(self, code: str, cell: dict[str, Any]) -> bool:
        return self._health(code, cell)["weak"]

    def _level(self, code: str, cell: dict[str, Any]) -> str:
        """Health level as in the details, for the list and the start check."""
        # Use K2's exact median, not the rounded display value. Never
        # transmit the histories or recompute all the peers per cell.
        h, rules = self._health(code, cell), self.data["rules"]
        recent = []
        for value in reversed(cell.get("ir", [])):
            if value:
                recent.append(value)
                if len(recent) == 6:
                    break
        _, _, hits, own_hits, comparable = health.comparisons(recent[::-1], h["ir_base_mohm"], h["_median"], rules)
        return health.classify(cell, rules, h["weak_reasons"], comparable, hits, own_hits)[0]

    def cell_view(self, code: str, cell: dict[str, Any], *, overview=False) -> dict[str, Any]:
        h = self._health(code, cell).copy()
        h.pop("_median")
        if overview:
            h["level"] = self._level(code, cell)
            history = cell.get("history")
            h["last_used"] = (history[-1].get("ts") if history else None) or cell.get("last_charge_ts")
        model = r.MODELS[cell["model"]]
        last = h["last_test"]
        suggestion = None
        if (last and last["mah"] < int(cell["capacity_mah"]) * 0.9
                and cell.get("declined_test") != [last.get("ts"), last["mah"]]):
            suggestion = int(round(last["mah"] / 50) * 50)
        return {
            "code": code,
            "model": cell["model"],
            "model_label": model.label,
            "family": model.family,
            "nominal_mah": cell.get("nominal_mah"),
            "capacity_mah": cell["capacity_mah"],
            "note": cell.get("note", ""),
            "due": self.next_due(cell),
            "suggest_capacity": suggestion,
            "last_charge_ts": cell.get("last_charge_ts"),
            "created": cell.get("created"),
            **h,
            "last_test": {k: v for k, v in last.items() if k != "conditions"} if last else None,
        }

    def cells_index(self) -> dict[str, Any]:
        out = {}
        for code, c in self.data["cells"].items():
            h = self._health(code, c)
            due = self.next_due(c)
            # never tested, or the test is due: suggest the capacity test
            day = lambda ts: dt_util.as_local(dt_util.utc_from_timestamp(ts)).strftime("%d.%m.%Y")  # noqa: E731
            if due["test_ts"] is None and due["test_charges_left"] is None:
                why = ""
            elif not c.get("tests"):
                why = "noch nie getestet"
            elif due["test_charges_left"] == 0:
                n = int(c.get("charges_since_test", 0))
                why = f"{n} {'Ladung' if n == 1 else 'Ladungen'} seit dem letzten Test"
            elif due["test_ts"] and due["test_ts"] <= time.time():
                why = f"Test fällig seit {day(due['test_ts'])}"
            else:
                why = ""  # gentle charge needs no reason
            test_due = bool(why)
            out[code] = {
                "model": c["model"],
                "weak": h["weak"],
                "health_pct": h["health_pct"],
                "suggest": r.ACTION_TEST if test_due else r.ACTION_CHARGE,
                "suggest_why": why,
            }
        return out

    def decline_capacity(self, code: str, ts: float, mah: int) -> None:
        """Acknowledge only the test displayed when the user clicked No."""
        cell = self.data["cells"].get(code)
        tests = cell.get("tests") if cell else None
        if not tests or tests[-1].get("ts") != ts or tests[-1]["mah"] != mah:
            raise ValueError("Das Testergebnis hat sich geändert. Bitte öffne den Akku erneut.")
        cell["declined_test"] = [ts, mah]
        self._save()
        self._notify_listeners()

    def save_cell(self, code: str, payload: dict[str, Any]) -> dict[str, Any]:
        code = self._store_cell(code, payload)
        return self.cell_view(code, self.data["cells"][code])

    def _store_cell(self, code: str, payload: dict[str, Any]) -> str:
        model_key, num = r.parse_code(code)
        code = r.make_code(model_key, num)
        model = r.MODELS[model_key]
        if code not in self.data["cells"] and not self.chem_enabled(model.chemistry):
            raise ValueError(f"{self.chem_off_reason(model)}, neue Akkus lassen sich nicht anlegen")
        cell = self.data["cells"].get(code, {"created": time.time()})
        old_model = cell.get("model", model_key)
        nominal = int(payload.get("nominal_mah") or cell.get("nominal_mah") or model.default_mah)
        cap = int(payload.get("capacity_mah") or cell.get("capacity_mah") or nominal)
        lo, hi = max(100, model.default_mah // 4), min(10000, model.default_mah * 2)
        for name, val in (("Nennkapazität", nominal), ("Kapazität", cap)):
            if not lo <= val <= hi:
                raise ValueError(f"{name} {val} mAh passt nicht zu {model.label} (erlaubt {lo}–{hi} mAh)")
        # validate every program of the type with the new capacity before saving
        for action in r.programs_for_cell(model, nominal):
            r.program_params(model, cap, action, self.data["rules"], nominal_mah=nominal)
        self._health_cache.pop(old_model, None)
        self._health_cache.pop(model_key, None)
        cell.update(
            model=model_key,
            nominal_mah=nominal,
            capacity_mah=cap,
            note=str(payload.get("note", cell.get("note", "")))[:200],
        )
        self.data["cells"][code] = cell
        self._save()
        self._notify_listeners()
        return code

    def create_series(self, model_key: str, count: int, start: int, nominal_mah: int | None, note: str = "") -> list[str]:
        if model_key not in r.MODELS or not r.MODELS[model_key].numbered:
            raise ValueError("Unbekanntes Modell")
        if not 1 <= count <= 99 or not 1 <= start <= 99 or start + count - 1 > 99:
            raise ValueError("Nummern müssen zwischen 01 und 99 liegen")
        codes = [r.make_code(model_key, n) for n in range(start, start + count)]
        taken = [c for c in codes if c in self.data["cells"]]
        if taken:
            raise ValueError("Schon angelegt: " + ", ".join(taken))
        for c in codes:
            self._store_cell(c, {"nominal_mah": nominal_mah, "note": note})
        return codes

    def delete_cells(self, codes: list[str]) -> list[str]:
        """Delete cells. Refuses cells that are running right now."""
        active = self.busy_cells()
        wanted = [c if c in self.data["cells"] else r.canonical(c) for c in codes]
        missing = [c for c in wanted if c not in self.data["cells"]]
        if missing:
            raise ValueError("Nicht gefunden: " + ", ".join(missing))
        busy = [c for c in wanted if c in active]
        if busy:
            raise ValueError("Läuft gerade, erst stoppen: " + ", ".join(busy))
        for c in wanted:
            removed = self.data["cells"].pop(c)
            for kind in ("idle", "test", "refresh", "weak"):
                self.data["reminder_sent"].pop(f"{kind}:{c}", None)
                self.data["care"].get("later", {}).pop(f"{kind}:{c}", None)
            self._health_cache.pop(removed["model"], None)
            for m in self.hub.managers or [self]:
                m.predictor.invalidate(removed["model"])
            if self._archive:
                self._archive.discard(c)
            else:
                self._legacy_curves.pop(c, None)
        self._queue_curves()
        self._save()
        self._notify_listeners()
        return wanted

    def preview(
        self, model_key: str, capacity: int, overrides: dict[str, Any] | None = None, nominal: int | None = None
    ) -> dict[str, Any]:
        """Values each program of the type sends for this battery (read only)."""
        model = r.MODELS[model_key]
        out = {}
        for action in r.programs_for_cell(model, nominal):
            try:
                pp = r.program_params(model, capacity, action, self.data["rules"], nominal_mah=nominal)
                values, summary, err = {k: getattr(pp, k) for k in r.EDITABLE_FIELDS}, r.params_summary(pp, action), None
            except ValueError as e:
                values, summary, err = None, "", str(e)
            out[action] = {
                "label": r.program_label(model, action),
                "own": r.own_program(model, action) is not None,
                "values": values,
                "summary": summary,
                "error": err,
            }
        return out

    def save_types(self, types: list[dict[str, Any]]) -> None:
        clean = []
        for t in types:
            item = {
                "key": str(t.get("key", "")).strip(),
                "label": str(t.get("label", "")).strip(),
                "chem": t.get("chem"),
                "mah": int(t.get("mah") or 0),
            }
            if t.get("numbered") is False:
                item["numbered"] = False
            for k in ("max_ma", "test_cut_mv"):
                if t.get(k) not in (None, "", 0):
                    item[k] = int(t[k])
            if t.get("programs"):
                item["programs"] = t["programs"]
            clean.append(item)
        r.validate_types(clean)
        for item in clean:
            if item.get("programs"):
                progs = r.validate_programs(r._model_from({**item, "programs": None}), item["programs"])
                if progs:
                    item["programs"] = progs
                else:
                    item.pop("programs")
        new = {t["key"]: t for t in clean}
        old_keys = {t["key"] for t in self.data["types"]}
        for t in clean:
            ck = r.CHEM_BY_NAME[t["chem"]][0]
            if t["key"] not in old_keys and not self.chem_enabled(ck):
                raise ValueError(f"{t['key']}: {r.CHEMISTRIES[ck].label} ist in den Einstellungen abgeschaltet")
        for code, c in self.data["cells"].items():
            t = new.get(c["model"])
            if t is None:
                raise ValueError(f"Typ {c['model']} wird noch von {code} benutzt")
            if r.CHEM_BY_NAME[t["chem"]][0] != r.MODELS[c["model"]].chemistry:
                raise ValueError(f"{c['model']}: Akkuchemie kann nicht geändert werden, {code} existiert")
        old_types = self.data["types"]
        r.set_models(clean)
        try:
            for code, c in self.data["cells"].items():
                m = r.MODELS[c["model"]]
                for a in r.programs_for_cell(m, c.get("nominal_mah")):
                    r.program_params(m, int(c["capacity_mah"]), a, self.data["rules"], nominal_mah=c.get("nominal_mah"))
        except ValueError as err:
            r.set_models(old_types)
            raise ValueError(f"{code}: {err}") from err
        self._health_cache.clear()
        self.data["types"] = clean
        self._save()
        self._notify_listeners()

    def types_view(self) -> list[dict[str, Any]]:
        used: dict[str, int] = {}
        for c in self.data["cells"].values():
            used[c["model"]] = used.get(c["model"], 0) + 1
        out = []
        for t in self.data["types"]:
            m = r.MODELS.get(t["key"])
            out.append({
                **t, "numbered": t.get("numbered", True), "used": used.get(t["key"], 0),
                "chemistry": r.CHEM_BY_NAME[t["chem"]][0],
                "programs": t.get("programs", {}),
                # why break-in is missing for this type (panel hint only)
                "breakin_note": r.breakin_possible(m) if m and r.ACTION_BREAKIN in r.actions_for(m) else "",
                # what the panel needs to build own programs (F13)
                "functions": [
                    {"key": a, "label": r.ACTION_LABEL[a], "fields": r.program_fields(m, a),
                     "template": r.program_template(m, a, self.data["rules"])}
                    for a in r.programs_for(m, own=False)
                ] if m else [],
            })
        return out

    def _own_entity(self, entity_id: str) -> bool:
        from homeassistant.helpers import entity_registry as er

        ent = er.async_get(self.hass).async_get(entity_id)
        return ent is not None and ent.platform == DOMAIN

    def save_config(self, rules: dict[str, Any] | None, settings: dict[str, Any] | None) -> None:
        if rules:
            merged = {**self.data["rules"]}
            for k, v in rules.items():
                if k in r.DEFAULT_RULES:
                    merged[k] = r.check_rule(k, v)
            # make sure every cell still validates with the new rules
            for code, c in self.data["cells"].items():
                m = r.MODELS[c["model"]]
                for a in r.programs_for_cell(m, c.get("nominal_mah")):
                    try:
                        r.program_params(m, int(c["capacity_mah"]), a, merged, nominal_mah=c.get("nominal_mah"))
                    except ValueError as err:
                        raise ValueError(f"{code}: {err}") from err
        if settings:
            new = dict(self.data["settings"])
            for k, v in settings.items():
                if k in ("notify_targets", "reminder_targets"):
                    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                        raise ValueError(f"{k}: Liste von Diensten erwartet")
                    new[k] = [x.removeprefix("notify.") for x in v]
                elif k == "care_time":
                    if not isinstance(v, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", v):
                        raise ValueError("Bitte eine gültige Uhrzeit auswählen.")
                    new[k] = v
                elif k == "care_intervals":
                    new[k] = care.validated(v)
                elif k in ENTITY_SETTINGS:
                    if v is not None and not isinstance(v, str):
                        raise ValueError(f"{k}: Entität erwartet")
                    v = (v or "").strip()
                    if v and not v.startswith(ENTITY_SETTINGS[k] + "."):
                        raise ValueError(f"{k}: {ENTITY_SETTINGS[k]}.… erwartet")
                    if v and self._own_entity(v):
                        raise ValueError(f"{v} gehört zu dieser Integration und kann nicht die Steckdose sein")
                    if k == "plug_switch" and (owner := self.hub.plug_owner(v, self)):
                        # switching off after one run would cut the other charger
                        raise ValueError(f"{v} gehört schon zu „{self.hub.name_of(owner)}“. Jedes Ladegerät braucht eine eigene Steckdose.")
                    new[k] = v
                elif k == "chemistries":
                    if not isinstance(v, list) or not all(x in r.CHEMISTRIES for x in v):
                        raise ValueError("Akkuchemien: unbekannte Auswahl")
                    if not v:
                        raise ValueError("Mindestens eine Akkuchemie muss eingeschaltet sein")
                    new[k] = [x for x in r.CHEMISTRIES if x in v]
                elif k == "program_order":
                    new[k] = r.check_program_order(v)
                elif k in ("plug_auto_off", "emergency_button", "overlap_warning"):
                    if not isinstance(v, bool):
                        raise ValueError(f"{k}: true oder false erwartet")
                    new[k] = v
                elif k == "notify_url":
                    if v is not None and not isinstance(v, str):
                        raise ValueError("Ziel der Nachricht: Pfad erwartet")
                    v = (v or "").strip() or "/mc3000"
                    if not re.fullmatch(r"/(?![/\\])[^\s\\]*", v):
                        raise ValueError("Ziel der Nachricht: Pfad wie /mc3000 oder /dashboard-akkus/laden erwartet")
                    new[k] = v
                elif k in SETTING_RANGES:
                    if isinstance(v, bool) or (isinstance(v, float) and not v.is_integer()):
                        raise ValueError(f"{k}: ganze Zahl erwartet")
                    try:
                        val = int(v)
                    except (TypeError, ValueError) as err:
                        raise ValueError(f"{k}: keine Zahl") from err
                    lo, hi = SETTING_RANGES[k]
                    if not lo <= val <= hi:
                        raise ValueError(f"{k}: {val} liegt nicht zwischen {lo} und {hi}")
                    new[k] = val
        # without a plug it could never be unlocked, so one may be assigned then
        if settings and self.plug.locked and self.plug.switch and new.get("plug_switch") != self.plug.switch:
            raise ValueError("Steckdose erst nach Entriegeln des Not-Aus wechseln.")
        # assign only after both parts passed the checks
        if rules:
            self._health_cache.clear()
            self.data["rules"] = merged
        if settings:
            if new.get("plug_auto_off") and not self.data["settings"].get("plug_auto_off"):
                self.plug.forget_done()  # only runs finished from now on count
            if "care_intervals" not in settings:
                # Earlier panel versions still send the three global values.
                for field, (key, _) in care.LEGACY.items():
                    if key in settings and new[key] != self.data["settings"][key]:
                        new["care_intervals"] = care.intervals(new)
                        for chem, row in new["care_intervals"].items():
                            if field in row and not (field == "idle" and chem in ("ram", "nizn")):
                                row[field] = new[key]
            self.data["settings"] = new
            self.care.schedule()
            self.plug.setup()
        self._save()
        self._notify_listeners()

    # ------------------------------------------------------------ reminders

    def next_due(self, cell: dict[str, Any]) -> dict[str, Any]:
        model = r.MODELS[cell["model"]]
        chem = "ram" if model.chemistry == "ram" else care.BY_CHEM[model.chem]
        policy = dict(self.data["settings"]["care_intervals"][chem])
        if r.ACTION_TEST not in r.programs_for(model):
            # the type offers no capacity test (F13): no test reminder or suggestion
            policy.pop("test", None)
            policy.pop("charges", None)
        start = cell.get("created") or time.time()
        # "Löschen" in the reminders tab restarts a deadline as if checked (decision 18.12.2026)
        last_charge = max(cell.get("last_charge_ts") or start, cell.get("idle_ack") or 0)
        tests = cell.get("tests", [])
        real_test = (tests[-1].get("ts") if tests else None) or start
        last_test = max(real_test, cell.get("test_ack") or 0)
        charges = int(cell.get("charges_since_test", 0))
        if (cell.get("test_ack") or 0) > real_test:
            charges = max(0, charges - int(cell.get("test_ack_charges", 0)))
        return {
            "charge_ts": int(last_charge + policy["idle"] * DAY) if policy.get("idle") else None,
            "test_ts": int(last_test + policy["test"] * DAY) if policy.get("test") else None,
            "test_charges_left": max(0, policy["charges"] - charges) if policy.get("charges") else None,
        }

    def unlabeled_view(self) -> dict[str, Any]:
        """Statistics: finished runs without battery ID per program, since the last reset."""
        stats = self.data["unlabeled_stats"]
        counts = stats.get("counts", {})
        rows = [{"action": a, "label": r.ACTION_LABEL.get(a, a), "count": int(n)} for a, n in counts.items() if n]
        order = list(r.ACTION_LABEL)
        rows.sort(key=lambda x: order.index(x["action"]) if x["action"] in order else len(order))
        return {"since": stats.get("since"), "rows": rows, "total": sum(x["count"] for x in rows)}

    def unlabeled_reset(self) -> None:
        self.data["unlabeled_stats"] = {"since": int(time.time()), "counts": {}}
        self._save()

    def reminder_done(self, key: str) -> None:
        """Delete an open reminder: it returns only when its cause arises anew."""
        kind, _, code = key.partition(":")
        now = time.time()
        if kind in ("idle", "test", "weak") and code in self.data["cells"]:
            cell = self.data["cells"][code]
            if kind == "idle":
                cell["idle_ack"] = now
            elif kind == "test":
                cell["test_ack"] = now
                cell["test_ack_charges"] = int(cell.get("charges_since_test", 0))
            else:
                # back only when the rating changes
                cell["weak_ack"] = self.cell_view(code, cell, overview=True)["level"]
        else:
            raise ValueError("Dieser Hinweis ist nicht mehr offen.")
        self.data["reminder_sent"].pop(key, None)

    def reminders(self) -> list[dict[str, Any]]:
        now = time.time()
        out: list[dict[str, Any]] = []
        active = self.busy_cells()
        for code, c in sorted(self.data["cells"].items()):
            if code in active:
                continue
            due = self.next_due(c)
            if due["charge_ts"] and now >= due["charge_ts"]:
                out.append({"key": f"idle:{code}", "cell": code, "kind": "idle",
                            "text": f"{code} · Lagerzustand nach Datenblatt prüfen."})
            if (due["test_ts"] and now >= due["test_ts"]) or due["test_charges_left"] == 0:
                out.append({"key": f"test:{code}", "cell": code, "kind": "test",
                            "text": f"{code} · Kapazitätstest fällig."})
            weak = self._is_weak(code, c)
            level = self.cell_view(code, c, overview=True)["level"] if weak else None
            if "weak_ack" in c and c["weak_ack"] != level:
                # the rating changed (or the battery recovered): a deleted notice may return
                c.pop("weak_ack")
                self._save()
            if weak and c.get("weak_ack", "") == level:
                weak = False
            if weak:
                label = care.HEALTH_LABELS.get(level, "Akkuzustand prüfen")
                out.append({"key": f"weak:{code}", "cell": code, "kind": "weak", "level": level,
                            "text": f"{code} · {label}. Bitte die Akkudetails prüfen."})
        return out

    # ------------------------------------------------------------ state for UI

    def state(self) -> dict[str, Any]:
        slots = []
        for slot in SLOTS:
            st = self.statuses.get(slot)
            sess = self.data["sessions"].get(slot)
            d = st.to_dict() if st else None
            if d:
                d["chem_label"] = p.CHEM_NAMES.get(st.chem, "?")
                d["error_text"] = p.ERROR_TEXT_DE.get(st.status_text) if st.is_error else None
            sv = None
            if sess:
                params = sess.get("params", {})
                sv = {
                    **self._run_view(sess),
                    "model": sess.get("model"),
                    "action": sess["action"],
                    "started": sess.get("started"),
                    "finish": self.forecast(slot),
                    "stopping": bool(sess.get("stop_pending")),
                    "nominal_mah": int(params.get("capacity_mah", 0) / self.data["rules"]["capacity_cut_factor"]) if params else None,
                }
            last = None if sess or not st else self._last_runs.get(slot)
            slots.append({"slot": slot, "status": d, "session": sv, "last": last})
        chargers = self.hub.overview()
        return {
            "entry_id": self.entry_id,
            "chargers": chargers,
            "name": self.name if chargers else None,
            "connected": self.connected,
            "error": self.last_error,
            "version": self.version,
            "beep": self.basic.beep if self.basic and type(self.basic.beep) is bool else None,
            "plug": self.plug.view(),
            "emergency_button": self.data["settings"]["emergency_button"],
            "notify": bool(self.data["settings"]["notify_targets"]),
            "slots": slots,
            "banners": self.data["errors"] + self.banners,
            "models": [
                {"key": m.key, "label": m.label, "family": m.family, "numbered": m.numbered,
                 "chemistry": m.chemistry,
                 # a switched-off chemistry offers no programs; the card says why
                 "off": None if self.chem_enabled(m.chemistry) else self.chem_off_reason(m),
                 # with a battery number: the type's programs (F13)
                 "actions": self._offered(m, own=True),
                 # without a number: the chemistry's standard programs
                 "std_actions": self._offered(m, own=False)}
                for m in r.MODELS.values()
            ],
            "cells": self.cells_index(),
        }

