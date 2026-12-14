"""Sensors: target limit, status, last full charge."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import WinterReserveEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    runtime = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [TargetSensor(runtime), StatusSensor(runtime), LastFullSensor(runtime)]
    )


class TargetSensor(WinterReserveEntity, SensorEntity):
    _attr_native_unit_of_measurement = "%"
    _attr_icon = "mdi:battery-lock"

    def __init__(self, runtime) -> None:
        super().__init__(runtime, "target_limit")

    @property
    def native_value(self):
        return None if self.runtime.target is None else round(self.runtime.target)

    @property
    def extra_state_attributes(self):
        r = self.runtime
        return {
            "dynamische_grenze": round(r.dyn),
            "prognose_bonus": r.bonus,
            "geschrieben": r.applied,
            "heute_voll": r.full_today,
        }


class StatusSensor(WinterReserveEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:information-outline"

    def __init__(self, runtime) -> None:
        super().__init__(runtime, "status")

    @property
    def native_value(self):
        return self.runtime.status[:255]

    @property
    def extra_state_attributes(self):
        r = self.runtime
        return {
            "prognose_ok": r.forecast_ok,
            "prognose_abgerufen": r.forecast_at.isoformat() if r.forecast_at else None,
            "letzte_tagesauswertung": r.last_eval.isoformat() if r.last_eval else None,
        }


class LastFullSensor(WinterReserveEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, runtime) -> None:
        super().__init__(runtime, "last_full")

    @property
    def native_value(self):
        return self.runtime.last_full
