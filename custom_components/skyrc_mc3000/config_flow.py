"""Config flow: Bluetooth discovery or manual pick from seen devices."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import CONF_ADDRESS, DEVICE_NAMES, DOMAIN, NAME


def _is_mc3000(info: BluetoothServiceInfoBleak) -> bool:
    return bool(info.name) and any(n in info.name for n in DEVICE_NAMES)


class MC3000ConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._discovered: dict[str, str] = {}
        self._address: str | None = None

    async def async_step_bluetooth(self, discovery_info: BluetoothServiceInfoBleak) -> ConfigFlowResult:
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()
        if not _is_mc3000(discovery_info):
            return self.async_abort(reason="not_supported")
        self._address = discovery_info.address
        self.context["title_placeholders"] = {"name": f"{NAME} ({discovery_info.address[-5:]})"}
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        assert self._address
        if user_input is not None:
            return self.async_create_entry(title=NAME, data={CONF_ADDRESS: self._address})
        self._set_confirm_only()
        return self.async_show_form(
            step_id="confirm", description_placeholders={"address": self._address}
        )

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            await self.async_set_unique_id(address, raise_on_progress=False)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=NAME, data={CONF_ADDRESS: address})

        current = self._async_current_ids(include_ignore=False)
        for info in async_discovered_service_info(self.hass, connectable=True):
            if info.address in current or not _is_mc3000(info):
                continue
            self._discovered[info.address] = f"{info.name} ({info.address}, {info.rssi} dBm)"
        if not self._discovered:
            return self.async_abort(reason="no_devices_found")
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_ADDRESS): vol.In(self._discovered)}),
        )
