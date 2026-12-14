"""Config and options flow: pick the entities of the battery and the weather."""

from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.selector import EntitySelector, EntitySelectorConfig

from .const import CONF_MANUAL, CONF_MIN_SOC, CONF_SOC, CONF_WEATHER, DOMAIN, NAME

REQUIRED = {
    CONF_SOC: "sensor",
    CONF_MIN_SOC: "number",
    CONF_WEATHER: "weather",
}


def _schema(defaults: dict) -> vol.Schema:
    fields = {
        vol.Required(key, default=defaults[key]) if key in defaults else vol.Required(key): EntitySelector(
            EntitySelectorConfig(domain=domain)
        )
        for key, domain in REQUIRED.items()
    }
    manual_key = (
        vol.Optional(CONF_MANUAL, description={"suggested_value": defaults.get(CONF_MANUAL)})
    )
    fields[manual_key] = EntitySelector(EntitySelectorConfig(domain="switch"))
    return vol.Schema(fields)


class WinterReserveFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_MIN_SOC])
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=NAME, data=user_input)
        return self.async_show_form(step_id="user", data_schema=_schema({}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return WinterReserveOptionsFlow()


class WinterReserveOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            # An emptied optional field must really remove the manual-mode entity.
            user_input.setdefault(CONF_MANUAL, None)
            return self.async_create_entry(title="", data=user_input)
        current = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(step_id="init", data_schema=_schema(current))
