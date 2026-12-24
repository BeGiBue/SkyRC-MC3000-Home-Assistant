"""Config flow: Bluetooth discovery, pick from seen devices, or enter the address."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol
from homeassistant.components import bluetooth
from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers import device_registry as dr

from .const import CONF_ADDRESS, CONF_ENTITY_PREFIX, DEVICE_NAMES, DOMAIN, NAME, PRODUCT_CODE, SERVICE_UUID

MANUAL = "manual"
CONF_NAME = "name"
ADDRESS_RE = re.compile(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$")


def _is_mc3000(info: BluetoothServiceInfoBleak) -> bool:
    """The charger's service plus its part number or one of its names.

    The service UUID alone is common (simple BLE serial modules), the names
    alone too ("Charger", the TI sample "SimpleBLEPeripheral"). The MC3000
    sends its part number 100083 in the manufacturer data even when the
    name is missing from the advertisement."""
    if SERVICE_UUID not in [u.lower() for u in info.service_uuids]:
        return False
    if any(PRODUCT_CODE in bytes(data) for data in (info.manufacturer_data or {}).values()):
        return True
    return bool(info.name) and any(info.name.startswith(n) for n in DEVICE_NAMES)


class MC3000ConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._discovered: dict[str, str] = {}
        self._address: str | None = None

    def _name_field(self) -> dict[Any, Any]:
        """A further charger gets a name of its own; one alone needs none."""
        titles = {e.title for e in self._async_current_entries(include_ignore=False)}
        if not titles:
            return {}
        number = 2
        while f"{NAME} {number}" in titles:
            number += 1
        return {vol.Optional(CONF_NAME, default=f"{NAME} {number}"): str}

    async def async_step_bluetooth(self, discovery_info: BluetoothServiceInfoBleak) -> ConfigFlowResult:
        await self.async_set_unique_id(discovery_info.address.upper())
        self._abort_if_unique_id_configured()
        if not _is_mc3000(discovery_info):
            return self.async_abort(reason="not_supported")
        self._address = discovery_info.address.upper()
        self.context["title_placeholders"] = {"name": f"{NAME} ({self._address[-5:]})"}
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        assert self._address
        if user_input is not None:
            return self.async_create_entry(title=self._title(user_input), data={CONF_ADDRESS: self._address})
        self._set_confirm_only()
        return self.async_show_form(
            step_id="confirm", data_schema=vol.Schema(self._name_field()),
            description_placeholders={"address": self._address},
        )

    @staticmethod
    def _title(user_input: dict[str, Any]) -> str:
        return str(user_input.get(CONF_NAME) or "").strip()[:40] or NAME

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            if user_input[CONF_ADDRESS] == MANUAL:
                return await self.async_step_manual()
            return await self._create(user_input[CONF_ADDRESS], self._title(user_input))

        # The charger may send its name only on request. Ask the proxies for
        # a short active sweep first (Home Assistant 2026.6 and newer).
        if hasattr(bluetooth, "async_request_active_scan"):
            await bluetooth.async_request_active_scan(self.hass, 10)

        german = str(self.hass.config.language or "en").lower().startswith("de")
        unnamed, manual = ("ohne Namen", "Adresse selbst eingeben") if german else ("no name", "Enter the address")
        current = self._async_current_ids(include_ignore=False)
        for info in async_discovered_service_info(self.hass, connectable=True):
            addr = info.address.upper()
            if addr in current or not _is_mc3000(info):
                continue
            self._discovered[addr] = f"{info.name or unnamed} ({addr}, {info.rssi} dBm)"
        if not self._discovered:
            return await self.async_step_manual()
        options = {**self._discovered, MANUAL: manual}
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_ADDRESS): vol.In(options), **self._name_field()}),
        )

    async def async_step_manual(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            address = user_input[CONF_ADDRESS].strip().upper().replace("-", ":")
            if not ADDRESS_RE.match(address):
                errors[CONF_ADDRESS] = "invalid_address"
            else:
                return await self._create(address, self._title(user_input))
        return self.async_show_form(
            step_id="manual",
            data_schema=vol.Schema({vol.Required(CONF_ADDRESS): str, **self._name_field()}),
            errors=errors,
        )

    async def _create(self, address: str, title: str) -> ConfigFlowResult:
        await self.async_set_unique_id(address, raise_on_progress=False)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=title, data={CONF_ADDRESS: address})

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Replace the Bluetooth connection without changing the storage key."""
        entry = self._get_reconfigure_entry()
        old = entry.data[CONF_ADDRESS]
        errors = {}
        if user_input is not None:
            address = user_input[CONF_ADDRESS].strip().upper().replace("-", ":")
            if not ADDRESS_RE.fullmatch(address):
                errors[CONF_ADDRESS] = "invalid_address"
            elif address == old:
                return self.async_abort(reason="already_configured")
            else:
                await self.async_set_unique_id(address)
                self._abort_if_unique_id_configured()
                manager = getattr(entry, "runtime_data", None)
                if (manager is None or manager.data["sessions"] or manager.start_lock.locked()
                        or any(st.is_working for st in manager.statuses.values())):
                    return self.async_abort(reason="not_idle")
                prefix = entry.data.get(CONF_ENTITY_PREFIX, old)
                registry = dr.async_get(self.hass)
                device = next(
                    (item for item in dr.async_entries_for_config_entry(registry, entry.entry_id)
                     if (DOMAIN, prefix) in item.identifiers),
                    None,
                )
                target = (dr.CONNECTION_BLUETOOTH, address)
                if hasattr(registry, "async_get_devices"):
                    others = registry.async_get_devices(connections={target})
                else:
                    others = [registry.async_get_device(connections={target})]
                if any(other and other != device for other in others):
                    return self.async_abort(reason="already_configured")
                if device:
                    connections = set(device.connections)
                    connections.discard((dr.CONNECTION_BLUETOOTH, old))
                    registry.async_update_device(device.id, new_connections=connections | {target})
                return self.async_update_reload_and_abort(
                    entry, unique_id=address,
                    data_updates={CONF_ADDRESS: address, CONF_ENTITY_PREFIX: prefix},
                )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema({vol.Required(CONF_ADDRESS): str}),
            description_placeholders={"address": old},
            errors=errors,
        )
