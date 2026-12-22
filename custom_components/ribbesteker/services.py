"""Services: start, confirm_step, oven_set, skip_phase, extend_phase, abort, reset,
dry_run, stop_dry_run, record_core_temperature and set_probe_trusted."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

from .const import DOMAIN, READING_MAX, READING_MIN
from .data import get_coordinator
from .dry_run import DEFAULT_SPEED, MAX_SPEED

SERVICE_START = "start"
SERVICE_CONFIRM_STEP = "confirm_step"
SERVICE_OVEN_SET = "oven_set"
SERVICE_SKIP_PHASE = "skip_phase"
SERVICE_EXTEND_PHASE = "extend_phase"
SERVICE_ABORT = "abort"
SERVICE_RESET = "reset"
SERVICE_DRY_RUN = "dry_run"
SERVICE_STOP_DRY_RUN = "stop_dry_run"
SERVICE_RECORD_CORE = "record_core_temperature"
SERVICE_SET_PROBE_TRUSTED = "set_probe_trusted"

START_SCHEMA = vol.Schema(
    {
        vol.Optional("recipe"): cv.string,
        vol.Optional("start_time"): cv.datetime,
        vol.Optional("estimate"): cv.string,
    }
)
DRY_RUN_SCHEMA = vol.Schema(
    {
        vol.Optional("recipe"): cv.string,
        vol.Optional("estimate"): cv.string,
        vol.Optional("speed", default=DEFAULT_SPEED): vol.All(
            vol.Coerce(float), vol.Range(min=1, max=MAX_SPEED)
        ),
        vol.Optional("start_in", default=0): vol.All(vol.Coerce(float), vol.Range(min=0, max=600)),
        vol.Optional("auto_confirm", default=False): cv.boolean,
        vol.Optional("use_oven", default=False): cv.boolean,
    }
)
RECORD_CORE_SCHEMA = vol.Schema(
    {
        vol.Required("temperature"): vol.All(
            vol.Coerce(float), vol.Range(min=READING_MIN, max=READING_MAX)
        )
    }
)
SET_PROBE_TRUSTED_SCHEMA = vol.Schema(
    {vol.Required("probe"): cv.entity_id, vol.Required("trusted"): cv.boolean}
)
EXTEND_SCHEMA = vol.Schema(
    {vol.Required("minutes"): vol.All(vol.Coerce(float), vol.Range(min=-240, max=240))}
)


@callback
def async_register_services(hass: HomeAssistant) -> None:
    async def start(call: ServiceCall) -> None:
        start_time = call.data.get("start_time")
        if start_time is not None:
            start_time = dt_util.as_utc(
                start_time if start_time.tzinfo else start_time.replace(tzinfo=dt_util.get_default_time_zone())
            )
        get_coordinator(hass).start(
            recipe_id=call.data.get("recipe"),
            start_time=start_time,
            estimate=call.data.get("estimate"),
        )

    def simple(method: str):
        async def handler(call: ServiceCall) -> None:
            getattr(get_coordinator(hass), method)()

        return handler

    async def extend(call: ServiceCall) -> None:
        get_coordinator(hass).extend(call.data["minutes"])

    async def dry_run(call: ServiceCall) -> None:
        get_coordinator(hass).start_dry_run(
            recipe_id=call.data.get("recipe"),
            estimate=call.data.get("estimate"),
            speed=call.data["speed"],
            start_in_minutes=call.data["start_in"],
            auto_confirm=call.data["auto_confirm"],
            use_oven=call.data["use_oven"],
        )

    async def record_core(call: ServiceCall) -> None:
        await get_coordinator(hass).async_record_core(call.data["temperature"])

    async def set_probe_trusted(call: ServiceCall) -> None:
        get_coordinator(hass).set_probe_trusted(call.data["probe"], call.data["trusted"])

    register = hass.services.async_register
    register(DOMAIN, SERVICE_START, start, schema=START_SCHEMA)
    register(DOMAIN, SERVICE_CONFIRM_STEP, simple("confirm"))
    register(DOMAIN, SERVICE_OVEN_SET, simple("oven_set"))
    register(DOMAIN, SERVICE_SKIP_PHASE, simple("skip"))
    register(DOMAIN, SERVICE_EXTEND_PHASE, extend, schema=EXTEND_SCHEMA)
    register(DOMAIN, SERVICE_ABORT, simple("abort"))
    register(DOMAIN, SERVICE_RESET, simple("reset"))
    register(DOMAIN, SERVICE_DRY_RUN, dry_run, schema=DRY_RUN_SCHEMA)
    register(DOMAIN, SERVICE_STOP_DRY_RUN, simple("stop_dry_run"))
    register(DOMAIN, SERVICE_RECORD_CORE, record_core, schema=RECORD_CORE_SCHEMA)
    register(
        DOMAIN, SERVICE_SET_PROBE_TRUSTED, set_probe_trusted, schema=SET_PROBE_TRUSTED_SCHEMA
    )
