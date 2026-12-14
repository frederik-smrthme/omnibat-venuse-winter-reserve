"""Shared entity base."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, NAME


class WinterReserveEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, runtime, key: str) -> None:
        self.runtime = runtime
        self._attr_translation_key = key
        self._attr_unique_id = f"{runtime.entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, runtime.entry.entry_id)},
            name=NAME,
            manufacturer="frederik-smrthme",
            model="Adaptive Entladegrenze",
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.runtime.entities.append(self)

    async def async_will_remove_from_hass(self) -> None:
        if self in self.runtime.entities:
            self.runtime.entities.remove(self)
        await super().async_will_remove_from_hass()
