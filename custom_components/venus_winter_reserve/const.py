"""Constants for Venus Winterreserve."""

DOMAIN = "venus_winter_reserve"
NAME = "Venus Winterreserve"

# Hardware floor of the Venus E: the discharge limit can never go lower.
HARD_MIN = 12

CONF_SOC = "soc"
CONF_MIN_SOC = "min_soc"
CONF_WEATHER = "weather"
CONF_MANUAL = "manual"

# User-adjustable settings (number entities) and their defaults.
SET_STEP_UP = "step_up"
SET_STEP_DOWN = "step_down"
SET_DYN_MAX = "dyn_max"
SET_FULL_THRESHOLD = "full_threshold"
SET_CLOUD_THRESHOLD = "cloud_threshold"

DEFAULTS = {
    SET_STEP_UP: 5.0,
    SET_STEP_DOWN: 10.0,
    SET_DYN_MAX: 60.0,
    SET_FULL_THRESHOLD: 98.0,
    SET_CLOUD_THRESHOLD: 60.0,
}

# key: (min, max, step, unit)
SETTING_RANGES = {
    SET_STEP_UP: (1, 20, 1, "%"),
    SET_STEP_DOWN: (1, 50, 1, "%"),
    SET_DYN_MAX: (HARD_MIN, 90, 1, "%"),
    SET_FULL_THRESHOLD: (85, 100, 1, "%"),
    SET_CLOUD_THRESHOLD: (0, 100, 5, "%"),
}

SUNNY_CONDITIONS = ("sunny", "partlycloudy")

TICK_SECONDS = 300
FORECAST_REFRESH_SECONDS = 1800
STARTUP_DELAY_SECONDS = 30
