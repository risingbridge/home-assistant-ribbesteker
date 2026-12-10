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
    Platform.SWITCH,
]

# Config entry data.
CONF_NAME = "name"
CONF_PROBE = "probe_entity"
# More probes in the same piece of meat (core/probes.py).
CONF_EXTRA_PROBES = "extra_probes"
# The readings are entered by hand (a helper), so gaps between them are normal.
CONF_PROBE_MANUAL = "probe_manual"
CONF_NOTIFY = "notify_services"
CONF_PERSISTENT = "persistent_notification"

DEFAULT_NAME = "Ribbe"

# The oven (PLAN.md §2): manual, entities the user picked, or a script.
CONF_OVEN_KIND = "oven_kind"
OVEN_MANUAL = "manual"
OVEN_ENTITIES = "entities"
OVEN_SCRIPT = "script"
CONF_OVEN_SETPOINT = "oven_setpoint"
CONF_OVEN_MODE = "oven_mode"
CONF_OVEN_POWER = "oven_power"
CONF_OVEN_START = "oven_start_button"
CONF_OVEN_STOP = "oven_stop_button"
CONF_OVEN_TEMPERATURE = "oven_temperature"
CONF_OVEN_READY = "oven_ready"
CONF_OVEN_SCRIPT = "oven_script"
# {"conventional": option, "fan": option, "off": option or missing}
CONF_MODE_MAP = "mode_map"

# Options: settings about this installation (PLAN.md §9.5).
OPT_WAIT_FOR_CONFIRM = "wait_for_confirm"
OPT_TURN_OFF_ON_ABORT = "turn_off_on_abort"
OPT_MAX_OVEN_TEMP = "max_oven_temp"
OPT_PROBE_STALE_MINUTES = "probe_stale_minutes"
OPT_PROBE_MAX_PLAUSIBLE = "probe_max_plausible"
OPT_COMMAND_ORDER = "command_order"
OPT_COMMAND_DELAY = "command_delay"
OPT_READBACK_DELAY = "readback_delay"

DEFAULT_OPTIONS: dict[str, Any] = {
    OPT_WAIT_FOR_CONFIRM: False,
    OPT_TURN_OFF_ON_ABORT: True,
    OPT_MAX_OVEN_TEMP: MAX_OVEN_TEMP,
    OPT_PROBE_STALE_MINUTES: 5,
    OPT_PROBE_MAX_PLAUSIBLE: 105,
    OPT_COMMAND_ORDER: "mode_temp_power",
    OPT_COMMAND_DELAY: 2,
    OPT_READBACK_DELAY: 60,
}

# Storage.
COOK_STORAGE_KEY = "ribbesteker_cook"
COOK_STORAGE_VERSION = 1
RECIPE_STORAGE_KEY = "ribbesteker_recipes"
RECIPE_STORAGE_VERSION = 1

# Bus event for automations: one per engine event and per oven command.
EVENT_STEP = "ribbesteker_step"

# Sent by the coordinator on every update, for the panel's live view.
SIGNAL_UPDATE = f"{DOMAIN}_update"

# Notification actions in the companion app. Done carries the phase: "RIBBESTEKER_DONE:slow".
ACTION_DONE = "RIBBESTEKER_DONE"
ACTION_OVEN_SET = "RIBBESTEKER_OVEN_SET"
# A text-input action: the reply is the core temperature.
ACTION_READING = "RIBBESTEKER_READING"

# Probe entity domains whose value Ribbesteker can set (a manual probe).
SETTABLE_PROBE_DOMAINS = ("input_number", "number")
# Range accepted for a hand-entered core reading.
READING_MIN = 0.0
READING_MAX = 120.0

# The cook's core history for the panel chart: one reading a minute, 36 h at most.
HISTORY_STEP = timedelta(minutes=1)
HISTORY_MAX = 36 * 60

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
