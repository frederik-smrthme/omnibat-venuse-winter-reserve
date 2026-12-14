"""Pure decision logic, free of Home Assistant imports so it can be unit tested."""

from __future__ import annotations

import math
from datetime import date, datetime
from typing import Any, Iterable

from .const import HARD_MIN, SUNNY_CONDITIONS


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if math.isfinite(value) else None


def is_sunny(entry: dict, cloud_threshold: float) -> bool:
    """A forecast day counts as sunny if cloud cover is below the threshold.

    Without cloud cover in the forecast, the condition decides.
    """
    clouds = _finite(entry.get("cloud_coverage"))
    if clouds is not None:
        return clouds < cloud_threshold
    return entry.get("condition") in SUNNY_CONDITIONS


def sun_flags(
    days: Iterable[tuple[date, dict]], today: date, cloud_threshold: float
) -> tuple[bool, bool]:
    """Return (sun tomorrow, sun the day after). A missing day counts as no sun."""
    by_day: dict[date, dict] = {}
    for day, entry in days:
        by_day.setdefault(day, entry)
    result = []
    for offset in (1, 2):
        wanted = date.fromordinal(today.toordinal() + offset)
        entry = by_day.get(wanted)
        result.append(entry is not None and is_sunny(entry, cloud_threshold))
    return result[0], result[1]


def evening_update(
    dyn: float,
    full_today: bool,
    reset_after_full: bool,
    step_up: float,
    step_down: float,
    dyn_max: float,
) -> float:
    """Daily step of the dynamic limit (Studer "adaptive SOC" style)."""
    if full_today:
        if reset_after_full:
            return float(HARD_MIN)
        return float(max(HARD_MIN, dyn - step_down))
    upper = max(HARD_MIN, dyn_max)
    return float(max(HARD_MIN, min(upper, dyn + step_up)))


def forecast_bonus(step_up: float, sun_tomorrow: bool, sun_day2: bool) -> float:
    """Sun ahead allows a deeper discharge tonight."""
    if sun_tomorrow:
        return 2 * step_up
    if sun_day2:
        return step_up
    return 0.0


def target_limit(dyn: float, bonus: float) -> float:
    return float(max(HARD_MIN, dyn - bonus))


def applied_limit(
    target: float,
    soc: float,
    entity_min: float | None = None,
    entity_max: float | None = None,
) -> int:
    """Value to write: never above the current SOC, never below the hardware floor.

    Raising the limit above the SOC could make some systems charge from the grid.
    """
    lower = HARD_MIN
    if entity_min is not None:
        lower = max(lower, math.ceil(entity_min))
    value = max(lower, min(round(target), math.floor(soc)))
    if entity_max is not None:
        value = min(value, math.floor(entity_max))
    return int(value)


def should_evaluate(
    now_local: datetime, sunset_local: datetime | None, last_eval: date | None
) -> bool:
    """Run the daily step once per day, on the first check after sunset."""
    today = now_local.date()
    if last_eval == today:
        return False
    if sunset_local is None:
        return now_local.hour >= 18
    return now_local >= sunset_local
