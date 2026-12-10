"""Connection state."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory

from .entity import MC3000Entity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([ConnectedSensor(entry.runtime_data, entry)])


class ConnectedSensor(MC3000Entity, BinarySensorEntity):
    _attr_translation_key = "connected"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, mgr, entry) -> None:
        super().__init__(mgr, entry, "connected")

    @property
    def is_on(self) -> bool:
        return self.manager.connected
