"""Beep on/off."""

from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory

from .protocol import valid_basic
from .entity import MC3000Entity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([BeepSwitch(entry.runtime_data, entry)])


class BeepSwitch(MC3000Entity, SwitchEntity):
    _attr_translation_key = "beep"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, mgr, entry) -> None:
        super().__init__(mgr, entry, "beep")

    @property
    def available(self) -> bool:
        basic = self.manager.basic
        return self.manager.connected and basic is not None and valid_basic(basic.to_dict())

    @property
    def is_on(self) -> bool | None:
        return self.manager.basic.beep if self.available else None

    async def async_turn_on(self, **kwargs) -> None:
        await self.manager.set_beep(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self.manager.set_beep(False)
