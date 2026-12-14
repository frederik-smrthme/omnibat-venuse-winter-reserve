"""Switches: automation on/off and reset after a full charge."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN
from .entity import WinterReserveEntity

# key: (runtime attribute, default, entity category)
SWITCHES = {
    "enabled": ("enabled", True, None),
    "reset_after_full": ("reset_after_full", False, EntityCategory.CONFIG),
}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    runtime = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(RuntimeSwitch(runtime, key) for key in SWITCHES)


class RuntimeSwitch(WinterReserveEntity, SwitchEntity, RestoreEntity):
    def __init__(self, runtime, key: str) -> None:
        super().__init__(runtime, key)
        self.attr, default, category = SWITCHES[key]
        self._attr_entity_category = category
        setattr(runtime, self.attr, default)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is not None and last.state in ("on", "off"):
            setattr(self.runtime, self.attr, last.state == "on")

    @property
    def is_on(self) -> bool:
        return bool(getattr(self.runtime, self.attr))

    async def _set(self, value: bool) -> None:
        setattr(self.runtime, self.attr, value)
        self.async_write_ha_state()
        self.runtime.request_tick()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False)
