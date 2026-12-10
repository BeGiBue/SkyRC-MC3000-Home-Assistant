"""Per-slot sensors."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfTemperature,
)

from .entity import MC3000Entity
from .protocol import SlotStatus

STATUS_OPTIONS = [
    "standby", "charging", "discharging", "resting", "done",
    "input_volt_low", "input_volt_high", "adc_error", "connection_break", "check_volt",
    "capacity_cut", "time_cut", "system_temp_high", "battery_temp_high", "short_circuit",
    "reverse_polarity", "error",
]


@dataclass(frozen=True, kw_only=True)
class SlotSensorDescription(SensorEntityDescription):
    value: Callable[[SlotStatus], Any]


DESCRIPTIONS = (
    SlotSensorDescription(
        key="status", translation_key="status", device_class=SensorDeviceClass.ENUM,
        options=STATUS_OPTIONS, value=lambda s: s.status_text,
    ),
    SlotSensorDescription(
        key="voltage", translation_key="voltage", entity_registry_enabled_default=False, device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.MILLIVOLT,
        suggested_unit_of_measurement=UnitOfElectricPotential.VOLT, suggested_display_precision=2,
        state_class=SensorStateClass.MEASUREMENT, value=lambda s: s.voltage_mv,
    ),
    SlotSensorDescription(
        key="current", translation_key="current", entity_registry_enabled_default=False, device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement=UnitOfElectricCurrent.MILLIAMPERE,
        state_class=SensorStateClass.MEASUREMENT, value=lambda s: s.current_ma,
    ),
    SlotSensorDescription(
        key="capacity", translation_key="capacity", entity_registry_enabled_default=False, native_unit_of_measurement="mAh",
        state_class=SensorStateClass.MEASUREMENT, value=lambda s: s.capacity_mah,
    ),
    SlotSensorDescription(
        key="temperature", translation_key="temperature", entity_registry_enabled_default=False, device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT, value=lambda s: s.temp_c,
    ),
    SlotSensorDescription(
        key="resistance", translation_key="resistance", entity_registry_enabled_default=False, native_unit_of_measurement="mΩ",
        state_class=SensorStateClass.MEASUREMENT, value=lambda s: s.ir_mohm,
    ),
)


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    mgr = entry.runtime_data
    ents: list[SensorEntity] = []
    for slot in range(4):
        ents.extend(SlotSensor(mgr, entry, slot, d) for d in DESCRIPTIONS)
        ents.append(SlotCellSensor(mgr, entry, slot))
        ents.append(SlotFinishSensor(mgr, entry, slot))
    async_add_entities(ents)


class SlotSensor(MC3000Entity, SensorEntity):
    entity_description: SlotSensorDescription

    def __init__(self, mgr, entry, slot: int, desc: SlotSensorDescription) -> None:
        super().__init__(mgr, entry, f"slot{slot + 1}_{desc.key}")
        self.slot = slot
        self.entity_description = desc
        self._attr_translation_placeholders = {"slot": str(slot + 1)}

    @property
    def available(self) -> bool:
        return self.manager.connected and self.slot in self.manager.statuses

    @property
    def native_value(self):
        st = self.manager.statuses.get(self.slot)
        return self.entity_description.value(st) if st else None


class SlotCellSensor(MC3000Entity, SensorEntity):
    _attr_translation_key = "cell"

    def __init__(self, mgr, entry, slot: int) -> None:
        super().__init__(mgr, entry, f"slot{slot + 1}_cell")
        self.slot = slot
        self._attr_translation_placeholders = {"slot": str(slot + 1)}

    @property
    def native_value(self):
        sess = self.manager.data["sessions"].get(self.slot)
        if not sess:
            return None
        return sess.get("cell") or "ohne Nr."

    @property
    def extra_state_attributes(self):
        sess = self.manager.data["sessions"].get(self.slot)
        if not sess:
            return None
        return {"action": sess.get("action"), "model": sess.get("model")}


class SlotFinishSensor(MC3000Entity, SensorEntity):
    """Expected end of the run; NiMH gives the latest possible time."""

    _attr_translation_key = "finish"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, mgr, entry, slot: int) -> None:
        super().__init__(mgr, entry, f"slot{slot + 1}_finish")
        self.slot = slot
        self._attr_translation_placeholders = {"slot": str(slot + 1)}

    @property
    def native_value(self):
        f = self.manager.forecast(self.slot)
        return datetime.fromtimestamp(f["ts"], UTC) if f else None

    @property
    def extra_state_attributes(self):
        f = self.manager.forecast(self.slot)
        return {"estimate": "latest" if f and f["kind"] == "spätestens" else "approximate"} if f else None
