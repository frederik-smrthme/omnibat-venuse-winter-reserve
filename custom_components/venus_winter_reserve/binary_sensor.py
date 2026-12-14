"""Binary sensors: sun tomorrow, sun the day after, full today."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import WinterReserveEntity

# key: (runtime attribute, icon)
SENSORS = {
    "sun_tomorrow": ("sun_tomorrow", "mdi:weather-sunny"),
    "sun_day_after": ("sun_day2", "mdi:weather-sunny"),
    "full_today": ("full_today", "mdi:battery-check"),
}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    runtime = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(RuntimeBinarySensor(runtime, key) for key in SENSORS)


class RuntimeBinarySensor(WinterReserveEntity, BinarySensorEntity):
    def __init__(self, runtime, key: str) -> None:
        super().__init__(runtime, key)
        self.attr, self._attr_icon = SENSORS[key]

    @property
    def is_on(self) -> bool:
        return bool(getattr(self.runtime, self.attr))
