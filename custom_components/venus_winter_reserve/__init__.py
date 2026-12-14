"""Venus Winterreserve: adaptive discharge limit for a Marstek Venus E (Omnibattery)."""

from __future__ import annotations

import asyncio
import logging
import math
from datetime import datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import SUN_EVENT_SUNSET
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.helpers.sun import get_astral_event_date
from homeassistant.util import dt as dt_util

from .const import (
    CONF_MANUAL,
    CONF_MIN_SOC,
    CONF_SOC,
    CONF_WEATHER,
    DEFAULTS,
    DOMAIN,
    FORECAST_REFRESH_SECONDS,
    HARD_MIN,
    SET_CLOUD_THRESHOLD,
    SET_DYN_MAX,
    SET_FULL_THRESHOLD,
    SET_STEP_DOWN,
    SET_STEP_UP,
    STARTUP_DELAY_SECONDS,
    TICK_SECONDS,
)
from .logic import (
    applied_limit,
    evening_update,
    forecast_bonus,
    should_evaluate,
    sun_flags,
    target_limit,
)

LOGGER = logging.getLogger(__name__)
PLATFORMS = ["binary_sensor", "number", "sensor", "switch"]
STORAGE_VERSION = 1


def _float(value) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


class WinterReserveRuntime:
    """Holds state, runs the periodic check and writes the discharge limit."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.cfg = {**entry.data, **entry.options}
        self.store: Store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self.lock = asyncio.Lock()
        self.entities: list = []
        self.unsubs: list = []

        # Persistent state (Store)
        self.dyn: float = float(HARD_MIN)
        self.full_today = False
        self.last_full: datetime | None = None
        self.last_eval = None  # date

        # Settings, restored by the number/switch entities
        self.settings: dict[str, float] = dict(DEFAULTS)
        self.enabled = True
        self.reset_after_full = False

        # Live values
        self.sun_tomorrow = False
        self.sun_day2 = False
        self.forecast_ok = False
        self.forecast_at: datetime | None = None
        self.bonus = 0.0
        self.target: float | None = None
        self.applied: int | None = None
        self.status = "Start"

    # ---------------------------------------------------------------- storage
    async def async_load(self) -> None:
        data = await self.store.async_load()
        if not data:
            # Fresh install: no evening step today, start at full usage.
            self.last_eval = dt_util.now().date()
            await self.async_save()
            return
        self.dyn = float(data.get("dyn", HARD_MIN))
        self.full_today = bool(data.get("full_today", False))
        if data.get("last_full"):
            self.last_full = dt_util.parse_datetime(data["last_full"])
        if data.get("last_eval"):
            self.last_eval = dt_util.parse_date(data["last_eval"])

    async def async_save(self) -> None:
        await self.store.async_save(
            {
                "dyn": self.dyn,
                "full_today": self.full_today,
                "last_full": self.last_full.isoformat() if self.last_full else None,
                "last_eval": self.last_eval.isoformat() if self.last_eval else None,
            }
        )

    # -------------------------------------------------------------- lifecycle
    async def async_start(self) -> None:
        self.unsubs.append(
            async_track_state_change_event(
                self.hass, [self.cfg[CONF_SOC]], self._soc_changed
            )
        )
        self.unsubs.append(
            async_track_time_interval(
                self.hass, self._scheduled_tick, timedelta(seconds=TICK_SECONDS)
            )
        )
        # Give Omnibattery and the weather integration time to come up.
        self.unsubs.append(
            async_call_later(self.hass, STARTUP_DELAY_SECONDS, self._scheduled_tick)
        )

    @callback
    def async_stop(self) -> None:
        while self.unsubs:
            self.unsubs.pop()()

    @callback
    def notify(self) -> None:
        for entity in self.entities:
            if entity.hass is not None:
                entity.async_write_ha_state()

    @callback
    def request_tick(self, force_forecast: bool = False) -> None:
        self.hass.async_create_task(self.async_tick(force_forecast=force_forecast))

    async def _scheduled_tick(self, _now=None) -> None:
        await self.async_tick()

    # ------------------------------------------------------------------ input
    def _soc(self) -> float | None:
        state = self.hass.states.get(self.cfg[CONF_SOC])
        return _float(state.state) if state else None

    @callback
    def _soc_changed(self, event: Event) -> None:
        new = event.data.get("new_state")
        soc = _float(new.state) if new else None
        if soc is None:
            return
        if not self.full_today and soc >= self.settings[SET_FULL_THRESHOLD]:
            self.full_today = True
            self.last_full = dt_util.utcnow()
            LOGGER.info("Vollladung erkannt (SOC %.1f %%)", soc)
            self.hass.async_create_task(self.async_save())
            self.notify()
        # Follow a rising SOC with the limit without waiting for the next tick,
        # but only while the limit is held below its target by the SOC.
        if self.target is None or self.applied is None:
            return
        if self.applied < round(self.target) and math.floor(soc) > self.applied:
            self.request_tick()

    async def _refresh_forecast(self, now: datetime, force: bool) -> None:
        if (
            not force
            and self.forecast_at is not None
            and (now - self.forecast_at).total_seconds() < FORECAST_REFRESH_SECONDS
        ):
            return
        weather = self.cfg[CONF_WEATHER]
        try:
            response = await self.hass.services.async_call(
                "weather",
                "get_forecasts",
                {"entity_id": weather, "type": "daily"},
                blocking=True,
                return_response=True,
            )
            forecast = (response or {}).get(weather, {}).get("forecast") or []
            days = []
            for entry in forecast:
                moment = dt_util.parse_datetime(str(entry.get("datetime", "")))
                if moment is not None:
                    days.append((dt_util.as_local(moment).date(), entry))
            self.sun_tomorrow, self.sun_day2 = sun_flags(
                days, now.date(), self.settings[SET_CLOUD_THRESHOLD]
            )
            self.forecast_ok = bool(days)
        except (HomeAssistantError, AttributeError, TypeError, ValueError) as err:
            # Without a forecast: no bonus, i.e. the conservative side.
            LOGGER.warning("Wetterprognose nicht abrufbar: %s", err)
            self.sun_tomorrow = self.sun_day2 = False
            self.forecast_ok = False
        self.forecast_at = now

    async def _maybe_evaluate(self, now: datetime) -> None:
        sunset = get_astral_event_date(self.hass, SUN_EVENT_SUNSET, now.date())
        sunset_local = dt_util.as_local(sunset) if sunset else None
        if not should_evaluate(now, sunset_local, self.last_eval):
            return
        old = self.dyn
        self.dyn = evening_update(
            self.dyn,
            self.full_today,
            self.reset_after_full,
            self.settings[SET_STEP_UP],
            self.settings[SET_STEP_DOWN],
            self.settings[SET_DYN_MAX],
        )
        LOGGER.info(
            "Tagesauswertung: heute voll=%s, dynamische Grenze %.0f -> %.0f %%",
            self.full_today,
            old,
            self.dyn,
        )
        self.full_today = False
        self.last_eval = now.date()
        await self.async_save()

    # ----------------------------------------------------------------- output
    async def async_tick(self, force_forecast: bool = False) -> None:
        async with self.lock:
            now = dt_util.now()
            await self._refresh_forecast(now, force_forecast)
            await self._maybe_evaluate(now)
            self.bonus = forecast_bonus(
                self.settings[SET_STEP_UP], self.sun_tomorrow, self.sun_day2
            )
            self.target = target_limit(self.dyn, self.bonus)
            await self._apply()
        self.notify()

    async def _apply(self) -> None:
        if not self.enabled:
            self.status = "Automatik aus"
            return
        manual = self.cfg.get(CONF_MANUAL)
        if manual and self.hass.states.is_state(manual, "on"):
            self.status = "Pausiert: manueller Modus aktiv"
            return
        soc = self._soc()
        if soc is None:
            self.status = "SOC nicht verfügbar"
            return
        limit_entity = self.cfg[CONF_MIN_SOC]
        state = self.hass.states.get(limit_entity)
        current = _float(state.state) if state else None
        if current is None:
            self.status = "Entladegrenze nicht verfügbar"
            return
        value = applied_limit(
            self.target,
            soc,
            _float(state.attributes.get("min")),
            _float(state.attributes.get("max")),
        )
        self.applied = value
        if abs(current - value) < 0.5:
            self.status = "OK"
            return
        try:
            await self.hass.services.async_call(
                "number",
                "set_value",
                {"entity_id": limit_entity, "value": value},
                blocking=True,
            )
        except HomeAssistantError as err:
            self.status = f"Schreibfehler: {err}"
            LOGGER.error("Entladegrenze %s %% nicht gesetzt: %s", value, err)
            return
        LOGGER.info("Entladegrenze %.0f -> %s %%", current, value)
        self.status = "OK"

    # -------------------------------------------------------- manual changes
    async def async_set_dyn(self, value: float) -> None:
        self.dyn = float(max(HARD_MIN, value))
        await self.async_save()
        self.request_tick()


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    runtime = WinterReserveRuntime(hass, entry)
    await runtime.async_load()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await runtime.async_start()
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    runtime: WinterReserveRuntime = hass.data[DOMAIN][entry.entry_id]
    runtime.async_stop()
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        hass.data[DOMAIN].pop(entry.entry_id)
    return ok
