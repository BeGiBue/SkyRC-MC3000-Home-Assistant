"""Base entity."""

from __future__ import annotations

from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import CONF_ADDRESS, CONF_ENTITY_PREFIX, DOMAIN
from .manager import MC3000Manager


class MC3000Entity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, manager: MC3000Manager, entry, key: str) -> None:
        self.manager = manager
        address = entry.data[CONF_ADDRESS]
        prefix = entry.data.get(CONF_ENTITY_PREFIX, address)
        self._attr_unique_id = f"{prefix}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, prefix)},
            connections={(CONNECTION_BLUETOOTH, address)},
            manufacturer="SkyRC",
            model="MC3000",
            name=entry.title,
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.manager.add_listener(self.async_write_ha_state))
