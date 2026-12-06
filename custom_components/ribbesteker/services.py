"""Services: start, confirm_step, oven_set, skip_phase, extend_phase, abort, reset."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .data import get_coordinator

SERVICE_START = "start"
SERVICE_CONFIRM_STEP = "confirm_step"
SERVICE_OVEN_SET = "oven_set"
SERVICE_SKIP_PHASE = "skip_phase"
SERVICE_EXTEND_PHASE = "extend_phase"
SERVICE_ABORT = "abort"
SERVICE_RESET = "reset"

START_SCHEMA = vol.Schema(
    {
        vol.Optional("recipe"): cv.string,
        vol.Optional("start_time"): cv.datetime,
        vol.Optional("estimate"): cv.string,
    }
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

    register = hass.services.async_register
    register(DOMAIN, SERVICE_START, start, schema=START_SCHEMA)
    register(DOMAIN, SERVICE_CONFIRM_STEP, simple("confirm"))
    register(DOMAIN, SERVICE_OVEN_SET, simple("oven_set"))
    register(DOMAIN, SERVICE_SKIP_PHASE, simple("skip"))
    register(DOMAIN, SERVICE_EXTEND_PHASE, extend, schema=EXTEND_SCHEMA)
    register(DOMAIN, SERVICE_ABORT, simple("abort"))
    register(DOMAIN, SERVICE_RESET, simple("reset"))
