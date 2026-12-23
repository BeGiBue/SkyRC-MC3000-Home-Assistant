"""Optional smart plug in front of the charger.

Switches the charger on and off, shows power and energy if the plug has
sensors for them, and can switch off once every slot is finished and all
results are saved, errors included. Error notifications offer to switch
off right away.
"""

from __future__ import annotations

import asyncio
import logging
import math
import time
from collections.abc import Callable
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later, async_track_state_change_event

if TYPE_CHECKING:
    from .manager import MC3000Manager

_LOGGER = logging.getLogger(__name__)

ACTION_OFF = "SKYRC_MC3000_OFF"
# case matters: mW is milli, MW is mega
ENERGY_FACTOR = {"Wh": 1.0, "kWh": 1000.0, "MWh": 1_000_000.0, "mWh": 0.001}
POWER_FACTOR = {"W": 1.0, "kW": 1000.0, "mW": 0.001}
# a switch-off is assumed to be under way this long after the command
OFF_PENDING_S = 30
# longest gap between two power readings that is still integrated
MAX_POWER_GAP_S = 6 * 3600
# check again this long after a planned switch-off could not happen yet
RETRY_S = 60
OFFERS_KEPT = 20


def _num(state: Any) -> float | None:
    try:
        value = float(state.state)
    except (AttributeError, TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None  # "nan" and "inf" are no readings


def _factor(state: Any, table: dict[str, float], default: str) -> float | None:
    """Factor for the unit; case only matters to tell milli from mega."""
    unit = str(state.attributes.get("unit_of_measurement") or default).replace(" ", "")
    if unit in table:
        return table[unit]
    low = unit.lower()
    if low.startswith("m"):
        return None  # mW or MW, mWh or MWh: ambiguous without the case
    return {k.lower(): v for k, v in table.items() if not k.lower().startswith("m")}.get(low)


EMERGENCY_TIMEOUT = 8


class Plug:
    def __init__(self, hass: HomeAssistant, mgr: MC3000Manager) -> None:
        self.hass = hass
        self.mgr = mgr
        self._unsubs: list[Callable[[], None]] = []
        self._off_timer: Callable[[], None] | None = None
        self._timer_switch = ""
        self._poll_seq = 0
        self._emergency_busy = False
        self._emergency_revision = uuid4().hex
        self._save_failed = False
        self._off_event = asyncio.Event()
        self._turning_on = 0
        self._on_event = asyncio.Event()
        self._switching_off = False
        self._off_requested = 0.0
        self._last_power: tuple[float, float] | None = None
        self._power_ent = ""

    # ------------------------------------------------------------ stored state

    @property
    def _st(self) -> dict[str, Any]:
        """Kept in the store, so a restart remembers errors and plans."""
        return self.mgr.data.setdefault("plug", {})

    @property
    def off_at(self) -> float | None:
        return self._st.get("off_at")

    @property
    def _s(self) -> dict[str, Any]:
        return self.mgr.data["settings"]

    @property
    def switch(self) -> str:
        return self._s.get("plug_switch") or ""

    @property
    def locked(self) -> bool:
        return bool(self._st.get("emergency")) or self._emergency_busy

    @property
    def emergency_revision(self) -> str:
        return self._emergency_revision

    @property
    def switching_off(self) -> bool:
        # some plugs report "off" a moment after the command returned
        return self._switching_off or time.time() - self._off_requested < OFF_PENDING_S

    # ------------------------------------------------------------ lifecycle

    @callback
    def setup(self) -> None:
        """(Re)subscribe to the configured entities."""
        if self.mgr.closed:
            return
        self._unsub()
        if self._off_timer and (self._timer_switch != self.switch or not self._s.get("plug_auto_off")):
            self.cancel_off()  # never switch off a plug that is no longer ours
        power = self._s.get("plug_power") or ""
        if power != self._power_ent:
            if self._power_ent:
                # close the open segment of the old sensor, then follow the new one
                self._integrate(time.time(), None)
            self._power_ent = power
        # the reading from before a restart is not carried over: nobody knows
        # what the charger drew while Home Assistant was down
        if self._last_power is None and (w := self._power_w()) is not None:
            self._set_last(time.time(), w)
        ids = [x for x in (self.switch, power, self._s.get("plug_energy")) if x]
        if ids:
            self._unsubs.append(async_track_state_change_event(self.hass, ids, self._changed))
        self._unsubs.append(self.hass.bus.async_listen("mobile_app_notification_action", self._action))
        if self.locked:
            self.cancel_off()
            if self.is_off and self.mgr.data["sessions"]:
                self.mgr.power_lost()
        if self.off_at and not self._off_timer and self.switch and self._s.get("plug_auto_off"):
            # planned before a restart: check again once the charger was read
            self._arm(max(self.off_at - time.time(), RETRY_S))

    @callback
    def _unsub(self) -> None:
        for u in self._unsubs:
            u()
        self._unsubs.clear()

    @callback
    def teardown(self) -> None:
        if self._power_ent and not self._s.get("plug_energy"):
            self._integrate(time.time(), None)  # count up to now, then stop
        self._unsub()
        if self._off_timer:
            self._off_timer()  # off_at stays stored for the next start
        self._off_timer = None

    # ------------------------------------------------------------ readings

    @property
    def is_off(self) -> bool:
        if not self.switch:
            return False
        st = self.hass.states.get(self.switch)
        return st is not None and st.state == "off"

    def _power_w(self) -> float | None:
        ent = self._s.get("plug_power")
        st = self.hass.states.get(ent) if ent else None
        val = _num(st)
        factor = _factor(st, POWER_FACTOR, "W") if val is not None else None
        return None if factor is None else val * factor

    def energy_wh(self) -> float | None:
        """A counter in Wh; only differences between two readings count."""
        ent = self._s.get("plug_energy")
        if ent:
            st = self.hass.states.get(ent)
            val = _num(st)
            factor = _factor(st, ENERGY_FACTOR, "kWh") if val is not None else None
            return None if factor is None else val * factor
        if self._s.get("plug_power"):
            self._integrate(time.time(), self._power_w())
            return self._int_wh()
        return None

    def _int_wh(self) -> float:
        value = self._st.get("int_wh")
        return float(value) if isinstance(value, (int, float)) and math.isfinite(value) else 0.0

    def _set_last(self, now: float, power: float | None) -> None:
        self._last_power = (now, power) if power is not None else None

    def _integrate(self, now: float, power: float | None) -> None:
        if self._last_power is not None:
            ts, w = self._last_power
            if 0 < now - ts <= MAX_POWER_GAP_S:
                self._st["int_wh"] = self._int_wh() + w * (now - ts) / 3600
        self._set_last(now, power)

    def view(self) -> dict[str, Any] | None:
        if not (self.switch or self._s.get("plug_power") or self._s.get("plug_energy")):
            return None

        def reading(ent: str | None) -> dict[str, Any] | None:
            st = self.hass.states.get(ent) if ent else None
            if _num(st) is None:
                return None
            return {"value": float(st.state), "unit": st.attributes.get("unit_of_measurement", "")}

        sw = self.hass.states.get(self.switch) if self.switch else None
        return {
            "switch": self.switch or None,
            "emergency": self.locked,
            "emergency_busy": self._emergency_busy,
            "emergency_pending_on": self.locked and bool(self._turning_on),
            "emergency_revision": self.emergency_revision,
            "emergency_save_failed": self._save_failed,
            "on": None if sw is None or sw.state not in ("on", "off") else sw.state == "on",
            "power": reading(self._s.get("plug_power")),
            "energy": reading(self._s.get("plug_energy")),
            "off_at": max(self.off_at, time.time()) if self._off_timer and self.off_at else None,
        }

    @callback
    def _changed(self, event: Event) -> None:
        ent = event.data.get("entity_id")
        new = event.data.get("new_state")
        old = event.data.get("old_state")
        if ent == self._s.get("plug_power") and not self._s.get("plug_energy"):
            self._integrate(time.time(), self._power_w())
        if ent == self.switch and new is not None:
            if new.state == "on":
                self._on_event.set()
            # only a real off -> on starts a new batch; "unavailable" is no power cycle
            if self.locked and new.state == "off":
                self._off_event.set()
                if self.mgr.data["sessions"]:
                    self.mgr.power_lost()
            elif new.state == "on" and old is not None and old.state == "off":
                self.new_batch()
                self.mgr.wake()
            elif new.state == "off" and old is not None and old.state == "on":
                # only a real on -> off; a plug that reports "off" while it starts
                # up must not end the runs (they end at the next read otherwise)
                self.cancel_off()
                self._st["had_done"] = False
                self.mgr.power_lost()
                self.mgr.save()
        self.mgr.notify()

    @callback
    def new_batch(self) -> None:
        self._st["had_done"] = False
        self._st["power_on"] = time.time()  # buttons of older notifications are void
        self._off_requested = 0.0
        self.mgr.save()

    @callback
    def forget_done(self) -> None:
        self._st["had_done"] = False

    # ------------------------------------------------------------ switching

    async def _cut(self, switch: str) -> None:
        self._off_event.clear()
        try:
            async with asyncio.timeout(EMERGENCY_TIMEOUT):
                await self.hass.services.async_call(
                    "switch", "turn_off", {"entity_id": switch}, blocking=True
                )
                if not self.is_off:
                    await self._off_event.wait()
        except Exception:
            _LOGGER.warning("Notabschaltung nicht bestätigt", exc_info=True)
        if self.is_off and self.mgr.data["sessions"]:
            self.mgr.power_lost()

    async def emergency(self, action: str, switch: str, revision: str) -> None:
        """Cut power without waiting for a Bluetooth operation or an archive write."""
        if not self.switch or switch != self.switch or self.mgr.closed:
            raise HomeAssistantError("Steckdose fehlt oder wurde geändert. Bitte neu auswählen.")
        if self._emergency_busy or revision != self.emergency_revision:
            raise HomeAssistantError("Zustand geändert. Bitte erneut prüfen.")
        unlock = action == "unlock"
        if unlock and (not self.locked or not self.is_off or self._turning_on or self.mgr.start_lock.locked()):
            raise HomeAssistantError("Entriegeln erst nach bestätigter Abschaltung und beendetem Startversuch.")
        if action not in ("cut", "unlock"):
            raise HomeAssistantError("Unbekannte Aktion")
        self._emergency_busy = True
        self._emergency_revision = uuid4().hex
        self.cancel_off()
        self._st["had_done"] = False
        self._st["emergency"] = True
        try:
            if not unlock:
                self.mgr.save()
                self.mgr.notify()
                await self._cut(switch)
            else:
                self._st["emergency"] = False
            try:
                await self.mgr._save_main()
                if unlock and not self.is_off:
                    self._st["emergency"] = True
                    await self.mgr._save_main()
            except (Exception, asyncio.CancelledError):
                self._st["emergency"] = True
                self._save_failed = True
                self.mgr.save()
                raise
            self._save_failed = False
            if not self.is_off or (unlock and self._st["emergency"]):
                raise HomeAssistantError("Abschaltung nicht bestätigt. Lader kann noch laufen. Steckdose prüfen.")
        finally:
            self._emergency_busy = False
            self._emergency_revision = uuid4().hex
            self.mgr.notify()

    async def turn(self, on: bool, not_after: float | None = None) -> None:
        if not self.switch:
            raise HomeAssistantError("Keine Steckdose eingerichtet")
        if on and self.locked:
            raise HomeAssistantError("NOT-AUS AKTIV. Einschalten gesperrt.")
        self.cancel_off()
        if on:
            # "Anlassen" also lands here: keep it on until the next batch
            self._st["had_done"] = False
            switch = self.switch
            self._turning_on += 1
            self._on_event.clear()
            try:
                await self.hass.services.async_call("switch", "turn_on", {"entity_id": switch}, blocking=True)
                # A switch may report its new state after its service returns.
                state = self.hass.states.get(switch)
                if state is None or state.state != "on":
                    try:
                        async with asyncio.timeout(EMERGENCY_TIMEOUT):
                            await self._on_event.wait()
                    except TimeoutError:
                        pass
            finally:
                try:
                    if self.locked and self.switch == switch:
                        await self._cut(switch)
                finally:
                    self._turning_on -= 1
                    self.mgr.notify()
            if self.locked:
                raise HomeAssistantError("NOT-AUS AKTIV. Einschalten widerrufen. Steckdose prüfen.")
            return
        # no start may slip in between saving and cutting the power
        async with self.mgr.start_lock:
            if not_after is not None and any(
                sess.get("started", 0) > not_after for sess in self.mgr.data["sessions"].values()
            ):
                # a start got in while the button was on its way
                self.mgr.send_plain("Ladegerät bleibt an", "Gerade wurde ein Schacht gestartet. Zum Ausschalten bitte die Karte öffnen.")
                return
            self._switching_off = True
            try:
                await self.mgr.flush()
                await self.hass.services.async_call(
                    "switch", "turn_off", {"entity_id": self.switch}, blocking=True
                )
                self._off_requested = time.time()
            finally:
                self._switching_off = False

    # ------------------------------------------------------------ notification action

    def offer(self, kind: str = "error") -> list[dict[str, str]] | None:
        """Action for a notification; each one has its own id."""
        if not self.switch:
            return None
        seq = int(self._st.get("offer_seq", 0)) + 1
        self._st["offer_seq"] = seq
        offers = self._st.setdefault("offers", {})
        offers[str(seq)] = {"ts": time.time(), "switch": self.switch, "kind": kind}
        for k in sorted(offers, key=int)[:-OFFERS_KEPT]:
            offers.pop(k)
        self.mgr.save()
        return [{"action": f"{ACTION_OFF}_{self.mgr.entry_id}_{seq}", "title": "Ladegerät ausschalten"}]

    @callback
    def _action(self, event: Event) -> None:
        action = str(event.data.get("action") or "")
        prefix = f"{ACTION_OFF}_{self.mgr.entry_id}_"
        if not action.startswith(prefix) or not self.switch:
            return
        offer = self._st.get("offers", {}).pop(action.removeprefix(prefix), None)
        self.mgr.save()
        if not isinstance(offer, dict) or offer.get("switch") != self.switch:
            return  # used already, or for a plug that is no longer set up
        sent = offer["ts"]
        if sent < float(self._st.get("power_on", 0)):
            return  # switched off and on since then: a new round
        if offer.get("kind") == "lost" and self.mgr.connected:
            self.mgr.send_plain("Ladegerät bleibt an", "Die Verbindung ist wieder da, die Ladung läuft weiter.")
            return
        newer = sorted(s + 1 for s, sess in self.mgr.data["sessions"].items() if sess.get("started", 0) > sent)
        manual = [s + 1 for s, st in self.mgr.statuses.items() if st.is_working and s not in self.mgr.data["sessions"]]
        if manual and not newer:
            newer = sorted(manual)
        if newer:
            # a run was started after that notification: an old button must not cut it
            self.mgr.send_plain(
                "Ladegerät bleibt an",
                (f"Schacht {newer[0]} wurde" if len(newer) == 1
                 else f"Schacht {', '.join(map(str, newer[:-1]))} und {newer[-1]} wurden")
                + " nach dieser Nachricht gestartet. Zum Ausschalten bitte die Karte öffnen.",
            )
            return
        _LOGGER.info("Charger switched off from a notification")
        self.hass.async_create_task(self._off_from_action(sent))

    @callback
    def drop_lost_offers(self) -> None:
        """The charger answers again: "connection lost" buttons are void."""
        offers = self._st.get("offers", {})
        for k in [k for k, o in offers.items() if isinstance(o, dict) and o.get("kind") == "lost"]:
            offers.pop(k)

    async def _off_from_action(self, sent: float) -> None:
        try:
            await self.turn(False, not_after=sent)
        except Exception:  # noqa: BLE001
            _LOGGER.warning("Switch-off from notification failed", exc_info=True)

    # ------------------------------------------------------------ automatic switch-off

    def _busy(self) -> bool:
        return bool(self.mgr.data["sessions"]) or any(st.is_working for st in self.mgr.statuses.values())

    def idle(self) -> bool:
        return not self._busy() and not self.mgr.start_lock.locked()

    @callback
    def run_ended(self, result: str) -> bool:
        """Called after a run is saved; True if a switch-off is planned."""
        if result in ("done", "error"):
            # an error ends a run too; errors and data are saved either way
            self._st["had_done"] = True
        return self.check()

    @callback
    def check(self) -> bool:
        """Plan the switch-off if everything is finished; True if planned."""
        if self.locked:
            return False
        if self._off_timer:
            return True
        if not (self.switch and self._s.get("plug_auto_off")) or not self._st.get("had_done"):
            return False
        if not self.idle() or self.mgr.closed or self._switch_state() != "on":
            return False
        delay = int(self._s.get("plug_off_delay_min", 2)) * 60
        self._st["off_at"] = time.time() + delay
        self._arm(delay)
        self.mgr.save()
        return True

    def _switch_state(self) -> str | None:
        st = self.hass.states.get(self.switch) if self.switch else None
        return st.state if st else None

    def _arm(self, delay: float) -> None:
        self._timer_switch = self.switch
        self._poll_seq = self.mgr.poll_seq
        self._off_timer = async_call_later(self.hass, delay, self._fire)

    @callback
    def cancel_off(self) -> None:
        if self._off_timer:
            self._off_timer()
        self._off_timer = None
        self._st.pop("off_at", None)

    async def _fire(self, _now: Any) -> None:
        self._off_timer = None
        if (
            not self._st.get("had_done")
            or not self._s.get("plug_auto_off")
            or self._timer_switch != self.switch
            or self.is_off
            or self._busy()
        ):
            self.cancel_off()
            self.mgr.notify()
            return
        # +2: the read that planned it may have read some slots before the last finish
        if (
            self.mgr.poll_seq < self._poll_seq + 2
            or not self.mgr.connected
            or self.mgr.start_lock.locked()
            or self._switch_state() != "on"  # e.g. plug unavailable: the call would do nothing
        ):
            # every slot must have been read after the plan: look again shortly
            self._arm(RETRY_S)
            return
        try:
            async with self.mgr.start_lock:
                self._switching_off = True
                try:
                    # every slot's results and curves on disk first; if that fails, stay on
                    await self.mgr.flush()
                    if self._busy():
                        return
                    await self.hass.services.async_call(
                        "switch", "turn_off", {"entity_id": self.switch}, blocking=True
                    )
                    self._off_requested = time.time()
                finally:
                    self._switching_off = False
        except Exception:  # noqa: BLE001
            _LOGGER.warning("Automatic switch-off skipped", exc_info=True)
        finally:
            self.cancel_off()
            self.mgr.save()
            self.mgr.notify()
