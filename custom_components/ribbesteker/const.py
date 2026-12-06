"""Constants for the Home Assistant layer."""

from __future__ import annotations

from datetime import timedelta
from typing import Any, Mapping

from homeassistant.const import Platform

from .core.recipe import MAX_OVEN_TEMP, Settings

DOMAIN = "ribbesteker"

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.DATETIME,
    Platform.SELECT,
    Platform.SENSOR,
]

# Config entry data.
CONF_NAME = "name"
CONF_PROBE = "probe_entity"
CONF_NOTIFY = "notify_services"
CONF_PERSISTENT = "persistent_notification"

DEFAULT_NAME = "Ribbe"

# Options: settings about this installation (PLAN.md §9.5).
OPT_WAIT_FOR_CONFIRM = "wait_for_confirm"
OPT_TURN_OFF_ON_ABORT = "turn_off_on_abort"
OPT_MAX_OVEN_TEMP = "max_oven_temp"
OPT_PROBE_STALE_MINUTES = "probe_stale_minutes"
OPT_PROBE_MAX_PLAUSIBLE = "probe_max_plausible"

DEFAULT_OPTIONS: dict[str, Any] = {
    OPT_WAIT_FOR_CONFIRM: False,
    OPT_TURN_OFF_ON_ABORT: True,
    OPT_MAX_OVEN_TEMP: MAX_OVEN_TEMP,
    OPT_PROBE_STALE_MINUTES: 5,
    OPT_PROBE_MAX_PLAUSIBLE: 105,
}

# Storage.
COOK_STORAGE_KEY = "ribbesteker_cook"
COOK_STORAGE_VERSION = 1
RECIPE_STORAGE_KEY = "ribbesteker_recipes"
RECIPE_STORAGE_VERSION = 1

# Bus event for automations: one per engine event and per oven command.
EVENT_STEP = "ribbesteker_step"

# Entity updates are throttled so a probe that reports every second does not write
# every second to the recorder. Phase and status changes go out at once.
ENTITY_UPDATE_COOLDOWN = timedelta(seconds=10)
# While a cook runs, time-based values (expected core, countdowns) are refreshed.
REFRESH_INTERVAL = timedelta(seconds=60)
# Probe readings are saved at most this often; commands and phase changes at once.
SAVE_DELAY_SECONDS = 30


def settings_from_options(options: Mapping[str, Any]) -> Settings:
    """Build the engine's installation settings from the options flow."""
    merged = {**DEFAULT_OPTIONS, **options}
    return Settings(
        max_oven_temp=min(float(merged[OPT_MAX_OVEN_TEMP]), MAX_OVEN_TEMP),
        wait_for_confirm=bool(merged[OPT_WAIT_FOR_CONFIRM]),
        turn_off_on_abort=bool(merged[OPT_TURN_OFF_ON_ABORT]),
        probe_stale_after=timedelta(minutes=float(merged[OPT_PROBE_STALE_MINUTES])),
        probe_max_plausible=float(merged[OPT_PROBE_MAX_PLAUSIBLE]),
    )
