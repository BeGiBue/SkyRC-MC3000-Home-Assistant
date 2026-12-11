"""Optional smart plug in front of the charger.

Switches the charger on and off, shows power and energy if the plug has
sensors for them, and can switch off once all runs ended well and their
data is saved.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later, async_track_state_change_event

if TYPE_CHECKING:
    from .manager import MC3000Manager

_LOGGER = logging.getLogger(__name__)

ACTION_OFF = "SKYRC_MC3000_OFF"
ENERGY_FACTOR = {"wh": 1.0, "kwh": 1000.0, "mwh": 1_000_000.0}
POWER_FACTOR = {"w": 1.0, "kw": 1000.0}
# longest gap between two power readings that is still integrated
MAX_POWER_GAP_S = 3600


def _num(state: Any) -> float | None:
    try:
        return float(state.state)
    except (AttributeError, TypeError, ValueError):
        return None


class Plug:
    def __init__(self, hass: HomeAssistant, mgr: MC3000Manager) -> None:
        self.hass = hass
        self.mgr = mgr
        self._unsubs: list[Callable[[], None]] = []
        self._off_timer: Callable[[], None] | None = None
        self.off_at: float | None = None
        # an error since the plug was switched on: no automatic switch-off
        self.batch_error = False
        self.had_done = False
        # energy integrated from the power sensor (plugs without energy meter)
        self._int_wh = 0.0
        self._last_power: tuple[float, float] | None = None

    # ------------------------------------------------------------ settings

    @property
    def _s(self) -> dict[str, Any]:
        return self.mgr.data["settings"]

    @property
    def switch(self) -> str:
        return self._s.get("plug_switch") or ""

    @property
    def action_id(self) -> str:
        return f"{ACTION_OFF}_{self.mgr.entry_id}"

    # ------------------------------------------------------------ lifecycle

    @callback
    def setup(self) -> None:
        """(Re)subscribe to the configured entities; a pending switch-off stays."""
        self._unsub()
        ids = [x for x in (self.switch, self._s.get("plug_power"), self._s.get("plug_energy")) if x]
        if ids:
            self._unsubs.append(async_track_state_change_event(self.hass, ids, self._changed))
        self._unsubs.append(self.hass.bus.async_listen("mobile_app_notification_action", self._action))
        self._last_power = None
        p = self._power_w()
        if p is not None:
            self._last_power = (time.time(), p)

    @callback
    def _unsub(self) -> None:
        for u in self._unsubs:
            u()
        self._unsubs.clear()

    @callback
    def teardown(self) -> None:
        self._unsub()
        self.cancel_off()

    # ------------------------------------------------------------ state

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
        if val is None:
            return None
        unit = str(st.attributes.get("unit_of_measurement", "W")).lower()
        return val * POWER_FACTOR.get(unit, 1.0)

    def energy_wh(self) -> float | None:
        """A counter in Wh; only differences between two readings count."""
        ent = self._s.get("plug_energy")
        if ent:
            st = self.hass.states.get(ent)
            val = _num(st)
            if val is None:
                return None
            unit = str(st.attributes.get("unit_of_measurement", "kWh")).lower()
            return val * ENERGY_FACTOR.get(unit, 1000.0)
        if self._s.get("plug_power"):
            self._integrate(time.time(), self._power_w())
            return self._int_wh
        return None

    def _integrate(self, now: float, power: float | None) -> None:
        if self._last_power is not None:
            ts, w = self._last_power
            if 0 < now - ts <= MAX_POWER_GAP_S:
                self._int_wh += w * (now - ts) / 3600
        self._last_power = (now, power) if power is not None else None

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
            "on": None if sw is None or sw.state not in ("on", "off") else sw.state == "on",
            "power": reading(self._s.get("plug_power")),
            "energy": reading(self._s.get("plug_energy")),
            "off_at": self.off_at,
        }

    @callback
    def _changed(self, event: Event) -> None:
        ent = event.data.get("entity_id")
        new = event.data.get("new_state")
        if ent == self._s.get("plug_power") and not self._s.get("plug_energy"):
            self._integrate(time.time(), self._power_w())
        if ent == self.switch and new is not None:
            old = event.data.get("old_state")
            if new.state == "on" and (old is None or old.state != "on"):
                self.batch_error = False
                self.had_done = False
                self.mgr.wake()
            elif new.state == "off":
                self.cancel_off()
        self.mgr.notify()

    # ------------------------------------------------------------ switching

    async def turn(self, on: bool) -> None:
        if not self.switch:
            raise HomeAssistantError("Keine Steckdose eingerichtet")
        self.cancel_off()
        if not on:
            await self.mgr.flush()
        await self.hass.services.async_call(
            "switch", "turn_on" if on else "turn_off", {"entity_id": self.switch}, blocking=True
        )

    @callback
    def _action(self, event: Event) -> None:
        if event.data.get("action") == self.action_id and self.switch:
            _LOGGER.info("Charger switched off from a notification")
            self.hass.async_create_task(self.turn(False))

    # ------------------------------------------------------------ automatic switch-off

    def _idle(self) -> bool:
        return (
            not self.mgr.data["sessions"]
            and not self.mgr.start_running
            and not any(st.is_working for st in self.mgr.statuses.values())
        )

    @callback
    def run_ended(self, result: str) -> bool:
        """Called after a run is saved; True if the switch-off is scheduled."""
        if result == "error":
            self.batch_error = True
        elif result == "done":
            self.had_done = True
        if not (self.switch and self._s.get("plug_auto_off")) or self.batch_error or not self.had_done:
            return False
        if not self._idle() or self.is_off:
            return False
        self.cancel_off()
        delay = int(self._s.get("plug_off_delay_min", 2)) * 60
        self.off_at = time.time() + delay
        self._off_timer = async_call_later(self.hass, delay, self._fire)
        return True

    @callback
    def cancel_off(self) -> None:
        if self._off_timer:
            self._off_timer()
        self._off_timer = None
        self.off_at = None

    async def _fire(self, _now: Any) -> None:
        self._off_timer = None
        self.off_at = None
        if not self._idle() or self.batch_error:
            self.mgr.notify()
            return
        try:
            # every slot's results and curves on disk first; if that fails, stay on
            await self.mgr.flush()
            if not self._idle() or self.batch_error:
                return
            await self.hass.services.async_call("switch", "turn_off", {"entity_id": self.switch}, blocking=True)
            self.had_done = False
        except Exception:  # noqa: BLE001
            _LOGGER.warning("Automatic switch-off skipped", exc_info=True)
        finally:
            self.mgr.notify()
