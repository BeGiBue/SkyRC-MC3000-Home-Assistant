"""SkyRC MC3000 battery charger integration."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import voluptuous as vol
from homeassistant.components import bluetooth, frontend, panel_custom, persistent_notification
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady, HomeAssistantError
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers import entity_registry as er

from . import i18n, storage
from .client import MC3000Client
from .const import (
    CARD_FILE,
    CONF_ADDRESS,
    CONF_ENTITY_PREFIX,
    DOMAIN,
    PANEL_COMPONENT,
    PANEL_FILE,
    PANEL_URL_PATH,
    STATIC_URL,
)
from .manager import MC3000Manager
from .shared import StorageBusy, hub_of
from .websocket import async_register_websocket

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.SWITCH]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type MC3000ConfigEntry = ConfigEntry[MC3000Manager]

FRONTEND_DIR = Path(__file__).parent / "frontend"
# cache-busting for the frontend files, taken from manifest.json
VERSION_TAG = json.loads((Path(__file__).parent / "manifest.json").read_text())["version"]


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    async_register_websocket(hass)
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(FRONTEND_DIR), cache_headers=False)]
    )
    frontend.add_extra_js_url(hass, f"{STATIC_URL}/{CARD_FILE}?v={VERSION_TAG}")
    _register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: MC3000ConfigEntry) -> bool:
    address: str = entry.data[CONF_ADDRESS]

    def device_getter():
        return bluetooth.async_ble_device_from_address(hass, address.upper(), connectable=True)

    def factory(on_disconnect):
        return MC3000Client(device_getter, entry.title, on_disconnect)

    manager = MC3000Manager(hass, entry.entry_id, factory, entry.title)
    try:
        await manager.async_load()
    except StorageBusy as err:
        raise ConfigEntryNotReady(translation_domain=DOMAIN, translation_key=err.key) from err
    except (ValueError, KeyError, TypeError) as err:
        # Never start with an empty list instead: the owner would not notice.
        _LOGGER.exception("Die gespeicherten Akkudaten sind beschädigt")
        raise ConfigEntryError(translation_domain=DOMAIN, translation_key="damaged_data") from err
    entry.runtime_data = manager
    entry.async_on_unload(manager.detach)  # also if the setup fails further down

    # Ask for active scanning for this one device. Since HA 2026.6, proxies in
    # "Auto" mode then scan actively for it now and then. Every advertisement
    # also wakes the reconnect loop.
    def _seen(_info, _change) -> None:
        manager.wake()

    entry.async_on_unload(
        bluetooth.async_register_callback(
            hass,
            _seen,
            {"address": address.upper(), "connectable": True},
            bluetooth.BluetoothScanningMode.ACTIVE,
        )
    )
    _disable_measurement_sensors(hass, entry, manager)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    from . import diagnostics  # imports this module itself

    manager.read_signal = lambda: diagnostics.read_signal(hass, address.upper())
    await manager.async_start()

    try:
        await panel_custom.async_register_panel(
            hass,
            webcomponent_name=PANEL_COMPONENT,
            frontend_url_path=PANEL_URL_PATH,
            module_url=f"{STATIC_URL}/{PANEL_FILE}?v={VERSION_TAG}",
            sidebar_title=i18n.panel_title(hass),
            sidebar_icon="mdi:battery-charging-high",
            require_admin=True,
            config={},  # the panel asks for the chargers itself
        )
    except ValueError:
        pass  # panel already registered by another entry
    return True


MEASUREMENT_KEYS = ("voltage", "current", "capacity", "temperature", "resistance")
FLAG_SENSORS_OFF = "measurement_sensors_off"


def _disable_measurement_sensors(hass: HomeAssistant, entry: MC3000ConfigEntry, manager: MC3000Manager) -> None:
    """Once, on update to 0.4.0: switch off the per-slot measurement sensors.

    Card and panel get their values directly; these sensors only filled the
    recorder every 5 s. New installs get them disabled by default. Runs only
    once, so a sensor the user turns back on stays on.
    """
    flags = manager.data.setdefault("flags", [])
    if FLAG_SENSORS_OFF in flags:
        return
    reg = er.async_get(hass)
    address = entry.data.get(CONF_ENTITY_PREFIX, entry.data[CONF_ADDRESS])
    for slot in range(1, 5):
        for key in MEASUREMENT_KEYS:
            entity_id = reg.async_get_entity_id("sensor", DOMAIN, f"{address}_slot{slot}_{key}")
            if entity_id and (ent := reg.async_get(entity_id)) and ent.disabled_by is None:
                reg.async_update_entity(entity_id, disabled_by=er.RegistryEntryDisabler.INTEGRATION)
    flags.append(FLAG_SENSORS_OFF)
    manager.save()


async def async_unload_entry(hass: HomeAssistant, entry: MC3000ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        await entry.runtime_data.async_stop()
        others = [
            e for e in hass.config_entries.async_loaded_entries(DOMAIN) if e.entry_id != entry.entry_id
        ]
        if not others:
            frontend.async_remove_panel(hass, PANEL_URL_PATH)
    return ok


async def async_remove_entry(hass: HomeAssistant, entry: MC3000ConfigEntry) -> None:
    """Batteries and history stay, also without any charger (decision 23.12.2026)."""
    async with hub_of(hass).lock:  # the same lock for every hub
        try:
            # only now: while waiting another hub may have taken over
            await storage.rescue(hass, entry.entry_id, f"{DOMAIN}.{entry.entry_id}", hub_of(hass))
        except Exception:  # noqa: BLE001 - the old file stays in any case
            _LOGGER.exception("Die Akkudaten des entfernten Ladegeräts konnten nicht übernommen werden")
            t = await i18n.async_translator(hass)
            persistent_notification.async_create(
                hass,
                t("Die Akkudaten des entfernten Ladegeräts konnten nicht in den gemeinsamen Speicher übernommen werden. Nach dem erneuten Einrichten kann die Akkuliste leer oder veraltet sein. Richte das Ladegerät noch nicht neu ein, sondern spiele ein Home-Assistant-Backup ein."),  # noqa: E501
                title=t("SkyRC MC3000: Akkudaten"), notification_id=f"{DOMAIN}_storage_removed")
        await storage.forget(hass, entry.entry_id, hub_of(hass))


def get_manager(hass: HomeAssistant, entry_id: str | None = None, *, exact: bool = False) -> MC3000Manager:
    """Manager of a charger; without an ID the first one that is set up.

    Never the next one while the first is restarting: a start or stop would
    reach the wrong charger. With exact, several chargers need an ID.
    """
    entries = hass.config_entries.async_entries(DOMAIN, include_ignore=False, include_disabled=False)
    if entry_id is None and exact and len(entries) > 1:
        raise HomeAssistantError("Mehrere Ladegeräte sind eingerichtet. Bitte eines auswählen.")
    for e in entries:
        if entry_id in (None, e.entry_id):
            if e.state is ConfigEntryState.LOADED:
                return e.runtime_data
            break
    raise HomeAssistantError("Kein MC3000 eingerichtet" if len(entries) < 2 else "Dieses Ladegerät ist nicht bereit")


def _register_services(hass: HomeAssistant) -> None:
    slot = vol.All(vol.Coerce(int), vol.Range(min=1, max=4))

    async def start(call: ServiceCall) -> dict:
        mgr = get_manager(hass, call.data.get("entry_id"), exact=True)
        cells = call.data.get("cells") or []
        reqs = []
        for i, s in enumerate(call.data["slots"]):
            reqs.append({
                "slot": s - 1,
                "cell": cells[i] if i < len(cells) else None,
                "model": call.data.get("model"),
            })
        res = await mgr.start(reqs, call.data["action"])
        failed = [f"Schacht {x['slot'] + 1}: {x['reason']}" for x in res if not x["ok"]]
        if failed and len(failed) == len(res):
            raise HomeAssistantError("; ".join(failed))
        return {"results": res}

    async def stop(call: ServiceCall) -> None:
        mgr = get_manager(hass, call.data.get("entry_id"), exact=True)
        # stop every slot, even if one of them does not confirm
        failed = []
        for s in call.data["slots"]:
            try:
                await mgr.stop(s - 1)
            except HomeAssistantError as err:
                failed.append(str(err))
        if failed:
            raise HomeAssistantError(" ".join(failed))

    from homeassistant.core import SupportsResponse

    hass.services.async_register(
        DOMAIN,
        "start",
        start,
        schema=vol.Schema(
            {
                vol.Required("slots"): vol.All([slot], vol.Length(min=1, max=4)),
                vol.Required("action"): vol.In(["charge", "fast", "turbo", "storage", "test", "discharge", "cycle", "breakin"]),
                vol.Optional("cells"): [cv.string],
                vol.Optional("model"): cv.string,
                vol.Optional("entry_id"): cv.string,
            }
        ),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        "stop",
        stop,
        schema=vol.Schema({vol.Required("slots"): vol.All([slot], vol.Length(min=1, max=4)), vol.Optional("entry_id"): cv.string}),
    )
