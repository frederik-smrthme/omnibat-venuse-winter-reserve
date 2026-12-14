"""Settings and the dynamic limit as number entities."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode, RestoreNumber
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, HARD_MIN, SET_CLOUD_THRESHOLD, SETTING_RANGES
from .entity import WinterReserveEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    runtime = hass.data[DOMAIN][entry.entry_id]
    entities = [DynamicLimitNumber(runtime)]
    entities += [SettingNumber(runtime, key) for key in SETTING_RANGES]
    async_add_entities(entities)


class SettingNumber(WinterReserveEntity, RestoreNumber):
    """A tuning parameter; its value survives restarts."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX

    def __init__(self, runtime, key: str) -> None:
        super().__init__(runtime, key)
        self.key = key
        low, high, step, unit = SETTING_RANGES[key]
        self._attr_native_min_value = low
        self._attr_native_max_value = high
        self._attr_native_step = step
        self._attr_native_unit_of_measurement = unit

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_number_data()
        if last is not None and last.native_value is not None:
            self.runtime.settings[self.key] = float(last.native_value)

    @property
    def native_value(self) -> float:
        return self.runtime.settings[self.key]

    async def async_set_native_value(self, value: float) -> None:
        self.runtime.settings[self.key] = float(value)
        self.async_write_ha_state()
        self.runtime.request_tick(force_forecast=self.key == SET_CLOUD_THRESHOLD)


class DynamicLimitNumber(WinterReserveEntity, NumberEntity):
    """The learned limit. Shown and settable, e.g. to reset it by hand."""

    _attr_mode = NumberMode.BOX
    _attr_native_min_value = HARD_MIN
    _attr_native_max_value = 90
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "%"
    _attr_icon = "mdi:battery-arrow-up-outline"

    def __init__(self, runtime) -> None:
        super().__init__(runtime, "dynamic_limit")

    @property
    def native_value(self) -> float:
        return round(self.runtime.dyn)

    async def async_set_native_value(self, value: float) -> None:
        await self.runtime.async_set_dyn(value)
        self.async_write_ha_state()
