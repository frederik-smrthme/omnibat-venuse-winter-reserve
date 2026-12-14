"""End-to-end test in a real Home Assistant core.

Needs pytest-homeassistant-custom-component; run with: pytest tests/test_integration.py
"""
from datetime import timedelta

import pytest
import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceResponse, SupportsResponse
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.venus_winter_reserve.const import DOMAIN

SOC = "sensor.venus_soc"
LIMIT = "number.venus_min_soc"
WEATHER = "weather.home"
MANUAL = "switch.venus_manual"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


def _forecast(sunny_tomorrow: bool):
    now = dt_util.now()
    out = []
    for offset in range(0, 4):
        day = (now + timedelta(days=offset)).replace(hour=12, minute=0, second=0)
        cond = "sunny" if (offset == 1 and sunny_tomorrow) else "cloudy"
        out.append({"datetime": day.isoformat(), "condition": cond})
    return out


async def _setup(hass: HomeAssistant, soc: float, limit: float, sunny_tomorrow: bool):
    writes = []
    hass.states.async_set(SOC, str(soc))
    hass.states.async_set(LIMIT, str(limit), {"min": 12, "max": 100})
    hass.states.async_set(WEATHER, "cloudy")
    hass.states.async_set(MANUAL, "off")

    async def set_value(call):
        writes.append(call.data["value"])
        hass.states.async_set(LIMIT, str(call.data["value"]), {"min": 12, "max": 100})

    async def get_forecasts(call) -> ServiceResponse:
        return {WEATHER: {"forecast": _forecast(sunny_tomorrow)}}

    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"soc": SOC, "min_soc": LIMIT, "weather": WEATHER, "manual": MANUAL},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    # Register fakes after setup: loading the number platform installs the real service.
    hass.services.async_register("number", "set_value", set_value)
    hass.services.async_register(
        "weather",
        "get_forecasts",
        get_forecasts,
        schema=vol.Schema({}, extra=vol.ALLOW_EXTRA),
        supports_response=SupportsResponse.ONLY,
    )
    runtime = hass.data[DOMAIN][entry.entry_id]
    return runtime, writes, entry


async def test_writes_limit_capped_by_soc(hass: HomeAssistant):
    runtime, writes, _ = await _setup(hass, soc=30, limit=12, sunny_tomorrow=False)
    runtime.dyn = 50
    await runtime.async_tick(force_forecast=True)
    assert writes[-1] == 30  # never above the SOC
    assert runtime.status == "OK"


async def test_sun_tomorrow_gives_bonus(hass: HomeAssistant):
    runtime, writes, _ = await _setup(hass, soc=80, limit=12, sunny_tomorrow=True)
    runtime.dyn = 50
    await runtime.async_tick(force_forecast=True)
    assert runtime.sun_tomorrow is True
    assert writes[-1] == 40  # 50 - 2 * 5


async def test_manual_mode_pauses(hass: HomeAssistant):
    runtime, writes, _ = await _setup(hass, soc=80, limit=12, sunny_tomorrow=False)
    hass.states.async_set(MANUAL, "on")
    runtime.dyn = 50
    writes.clear()
    await runtime.async_tick(force_forecast=True)
    assert writes == []
    assert runtime.status.startswith("Pausiert")


async def test_full_charge_detected_and_entities_exist(hass: HomeAssistant):
    runtime, _, _ = await _setup(hass, soc=80, limit=12, sunny_tomorrow=False)
    hass.states.async_set(SOC, "99")
    await hass.async_block_till_done()
    assert runtime.full_today is True
    states = [s.entity_id for s in hass.states.async_all() if "winterreserve" in s.entity_id]
    assert len(states) == 14, states


async def test_unload(hass: HomeAssistant):
    _, _, entry = await _setup(hass, soc=50, limit=12, sunny_tomorrow=False)
    assert await hass.config_entries.async_unload(entry.entry_id)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=10))
    await hass.async_block_till_done()


async def test_evening_reset_and_persistence(hass: HomeAssistant):
    runtime, _, entry = await _setup(hass, soc=80, limit=12, sunny_tomorrow=False)
    runtime.dyn = 55
    runtime.full_today = True
    runtime.reset_after_full = True
    runtime.last_eval = (dt_util.now() - timedelta(days=1)).date()
    late = dt_util.now().replace(hour=23, minute=0, second=0, microsecond=0)
    await runtime._maybe_evaluate(late)
    assert runtime.dyn == 12
    assert runtime.full_today is False

    runtime.dyn = 37
    await runtime.async_save()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.data[DOMAIN][entry.entry_id].dyn == 37
