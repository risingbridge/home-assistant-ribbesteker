"""Config flow (probe, notifications, oven) and options flow (installation settings).

Steps: user (name, probe, notify) → oven (manual, entities or script) → oven_entities →
oven_modes (if a program entity was picked) or oven_script. Reconfigure runs the same
steps from the probe on, with the current values filled in.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector

from .const import (
    CONF_MODE_MAP,
    CONF_NAME,
    CONF_NOTIFY,
    CONF_OVEN_KIND,
    CONF_OVEN_MODE,
    CONF_OVEN_POWER,
    CONF_OVEN_READY,
    CONF_OVEN_SCRIPT,
    CONF_OVEN_SETPOINT,
    CONF_OVEN_START,
    CONF_OVEN_STOP,
    CONF_OVEN_TEMPERATURE,
    CONF_PERSISTENT,
    CONF_EXTRA_PROBES,
    CONF_PROBE,
    CONF_PROBE_MANUAL,
    SETTABLE_PROBE_DOMAINS,
    DEFAULT_NAME,
    DEFAULT_OPTIONS,
    DOMAIN,
    OPT_COMMAND_DELAY,
    OPT_COMMAND_ORDER,
    OPT_MAX_OVEN_TEMP,
    OPT_PROBE_MAX_PLAUSIBLE,
    OPT_PROBE_STALE_MINUTES,
    OPT_READBACK_DELAY,
    OPT_TURN_OFF_ON_ABORT,
    OPT_WAIT_FOR_CONFIRM,
    OVEN_ENTITIES,
    OVEN_MANUAL,
    OVEN_SCRIPT,
)
from .core.recipe import MAX_OVEN_TEMP, OvenMode
from .oven import ORDERS

OVEN_ENTITY_KEYS = (
    CONF_OVEN_SETPOINT,
    CONF_OVEN_MODE,
    CONF_OVEN_POWER,
    CONF_OVEN_START,
    CONF_OVEN_STOP,
    CONF_OVEN_TEMPERATURE,
    CONF_OVEN_READY,
)
# Program names that are refused for conventional and fan: the user turns the grill on.
GRILL_WORDS = ("grill", "broil")


def _notify_selector(hass: HomeAssistant) -> selector.SelectSelector:
    services = sorted(hass.services.async_services_for_domain("notify"))
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=services,
            multiple=True,
            custom_value=True,
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


def _entity(domains: list[str], **extra: Any) -> selector.EntitySelector:
    return selector.EntitySelector(selector.EntitySelectorConfig(domain=domains, **extra))


def _probe_selector() -> selector.EntitySelector:
    # A probe sensor, or a helper for readings entered by hand (a manual probe).
    return selector.EntitySelector(
        selector.EntitySelectorConfig(
            filter=[
                {"domain": "sensor", "device_class": SensorDeviceClass.TEMPERATURE},
                {"domain": list(SETTABLE_PROBE_DOMAINS)},
            ]
        )
    )


def _optional(key: str, current: dict[str, Any]) -> vol.Optional:
    value = current.get(key)
    return vol.Optional(key, description={"suggested_value": value} if value else None)


class RibbestekerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up Ribbesteker: a name, the probe, notifications and the oven."""

    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    # ----- first part: probe and notifications --------------------------------

    def _probe_schema(self, with_name: bool) -> vol.Schema:
        d = self._data
        fields: dict[Any, Any] = {}
        if with_name:
            fields[vol.Required(CONF_NAME, default=d.get(CONF_NAME, DEFAULT_NAME))] = selector.TextSelector()
        fields[vol.Required(CONF_PROBE, default=d[CONF_PROBE]) if CONF_PROBE in d else vol.Required(CONF_PROBE)] = _probe_selector()
        fields[_optional(CONF_EXTRA_PROBES, d)] = selector.EntitySelector(
            selector.EntitySelectorConfig(
                domain="sensor", device_class=SensorDeviceClass.TEMPERATURE, multiple=True
            )
        )
        fields[vol.Optional(CONF_PROBE_MANUAL, default=d.get(CONF_PROBE_MANUAL, False))] = selector.BooleanSelector()
        fields[vol.Optional(CONF_NOTIFY, default=d.get(CONF_NOTIFY, []))] = _notify_selector(self.hass)
        fields[vol.Optional(CONF_PERSISTENT, default=d.get(CONF_PERSISTENT, True))] = selector.BooleanSelector()
        return vol.Schema(fields)

    def _probe_errors(self, user_input: dict[str, Any]) -> dict[str, str]:
        """Take over the first form, and say what is wrong with it."""
        # A cleared field is left out of the input.
        self._data.update({CONF_EXTRA_PROBES: [], **user_input})
        if self._data.get(CONF_PROBE_MANUAL) and self._data[CONF_EXTRA_PROBES]:
            return {CONF_EXTRA_PROBES: "manual_single"}
        return {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = self._probe_errors(user_input)
            if not errors:
                return await self.async_step_oven()
        return self.async_show_form(
            step_id="user", data_schema=self._probe_schema(True), errors=errors
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the probe, the notification targets or the oven."""
        if not self._data:
            self._data = dict(self._get_reconfigure_entry().data)
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = self._probe_errors(user_input)
            if not errors:
                return await self.async_step_oven()
        return self.async_show_form(
            step_id="reconfigure", data_schema=self._probe_schema(False), errors=errors
        )

    # ----- the oven -------------------------------------------------------------

    async def async_step_oven(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._data[CONF_OVEN_KIND] = user_input[CONF_OVEN_KIND]
            if user_input[CONF_OVEN_KIND] == OVEN_ENTITIES:
                return await self.async_step_oven_entities()
            if user_input[CONF_OVEN_KIND] == OVEN_SCRIPT:
                return await self.async_step_oven_script()
            self._clear_oven(keep=())
            return self._finish()
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_OVEN_KIND, default=self._data.get(CONF_OVEN_KIND, OVEN_MANUAL)
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[OVEN_MANUAL, OVEN_ENTITIES, OVEN_SCRIPT],
                        translation_key="oven_kind",
                        mode=selector.SelectSelectorMode.LIST,
                    )
                )
            }
        )
        return self.async_show_form(step_id="oven", data_schema=schema, last_step=False)

    async def async_step_oven_entities(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            setpoint = user_input[CONF_OVEN_SETPOINT]
            can_turn_off = (
                user_input.get(CONF_OVEN_POWER)
                or user_input.get(CONF_OVEN_STOP)
                or user_input.get(CONF_OVEN_MODE)  # an "off" program, asked next
                or setpoint.split(".")[0] in ("climate", "water_heater")
            )
            if not can_turn_off:
                errors["base"] = "no_off"
            else:
                self._clear_oven(keep=())
                self._data.update({k: v for k, v in user_input.items() if v})
                if self._data.get(CONF_OVEN_MODE):
                    return await self.async_step_oven_modes()
                return self._finish()
        current = {**self._data, **(user_input or {})}
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_OVEN_SETPOINT,
                    description={"suggested_value": current.get(CONF_OVEN_SETPOINT)},
                ): _entity(["number", "input_number", "climate", "water_heater"]),
                _optional(CONF_OVEN_MODE, current): _entity(["select", "input_select"]),
                _optional(CONF_OVEN_POWER, current): _entity(
                    ["switch", "input_boolean", "climate", "water_heater"]
                ),
                _optional(CONF_OVEN_START, current): _entity(["button", "input_button"]),
                _optional(CONF_OVEN_STOP, current): _entity(["button", "input_button"]),
                _optional(CONF_OVEN_TEMPERATURE, current): _entity(
                    ["sensor"], device_class=SensorDeviceClass.TEMPERATURE
                ),
                _optional(CONF_OVEN_READY, current): _entity(["binary_sensor"]),
            }
        )
        return self.async_show_form(
            step_id="oven_entities", data_schema=schema, errors=errors, last_step=False
        )

    async def async_step_oven_modes(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        mode_entity = self._data[CONF_OVEN_MODE]
        state = self.hass.states.get(mode_entity)
        options = list(state.attributes.get("options", [])) if state else []
        if not options:
            return self.async_abort(reason="no_programs")
        if user_input is not None:
            for mode in (OvenMode.CONVENTIONAL.value, OvenMode.FAN.value):
                if any(word in user_input[mode].lower() for word in GRILL_WORDS):
                    errors[mode] = "grill_not_allowed"
            off = user_input.get(OvenMode.OFF.value)
            can_turn_off = (
                off
                or self._data.get(CONF_OVEN_POWER)
                or self._data.get(CONF_OVEN_STOP)
                or self._data[CONF_OVEN_SETPOINT].split(".")[0] in ("climate", "water_heater")
            )
            if not can_turn_off:
                errors["base"] = "no_off"
            if not errors:
                self._data[CONF_MODE_MAP] = {k: v for k, v in user_input.items() if v}
                return self._finish()
        current = {**self._data.get(CONF_MODE_MAP, {}), **(user_input or {})}
        program = selector.SelectSelector(
            selector.SelectSelectorConfig(options=options, mode=selector.SelectSelectorMode.DROPDOWN)
        )

        def field(mode: str, required: bool) -> Any:
            value = current.get(mode) if current.get(mode) in options else None
            cls = vol.Required if required else vol.Optional
            return cls(mode, description={"suggested_value": value} if value else None)

        schema = vol.Schema(
            {
                field(OvenMode.CONVENTIONAL.value, True): program,
                field(OvenMode.FAN.value, True): program,
                field(OvenMode.OFF.value, False): program,
            }
        )
        return self.async_show_form(
            step_id="oven_modes",
            data_schema=schema,
            errors=errors,
            description_placeholders={"entity": mode_entity},
        )

    async def async_step_oven_script(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            self._clear_oven(keep=())
            self._data[CONF_OVEN_SCRIPT] = user_input[CONF_OVEN_SCRIPT]
            return self._finish()
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_OVEN_SCRIPT,
                    description={"suggested_value": self._data.get(CONF_OVEN_SCRIPT)},
                ): _entity(["script"])
            }
        )
        return self.async_show_form(step_id="oven_script", data_schema=schema)

    # ----- helpers --------------------------------------------------------------

    def _clear_oven(self, keep: tuple[str, ...]) -> None:
        for key in (*OVEN_ENTITY_KEYS, CONF_MODE_MAP, CONF_OVEN_SCRIPT):
            if key not in keep:
                self._data.pop(key, None)

    def _finish(self) -> ConfigFlowResult:
        if self.source == "reconfigure":
            return self.async_update_reload_and_abort(
                self._get_reconfigure_entry(), data=self._data
            )
        return self.async_create_entry(
            title=self._data[CONF_NAME],
            data=self._data,
            options=dict(DEFAULT_OPTIONS),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> RibbestekerOptionsFlow:
        return RibbestekerOptionsFlow()


def _box(min_: float, max_: float, step: float, unit: str) -> selector.NumberSelector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=min_, max=max_, step=step, unit_of_measurement=unit,
            mode=selector.NumberSelectorMode.BOX,
        )
    )


class RibbestekerOptionsFlow(OptionsFlowWithReload):
    """Installation settings. Everything about the food is in the recipe."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        current = {**DEFAULT_OPTIONS, **self.config_entry.options}
        fields: dict[Any, Any] = {
            vol.Required(OPT_WAIT_FOR_CONFIRM, default=current[OPT_WAIT_FOR_CONFIRM]): selector.BooleanSelector(),
            vol.Required(OPT_TURN_OFF_ON_ABORT, default=current[OPT_TURN_OFF_ON_ABORT]): selector.BooleanSelector(),
            vol.Required(OPT_MAX_OVEN_TEMP, default=current[OPT_MAX_OVEN_TEMP]): _box(50, MAX_OVEN_TEMP, 5, "°C"),
            vol.Required(OPT_PROBE_STALE_MINUTES, default=current[OPT_PROBE_STALE_MINUTES]): _box(1, 30, 1, "min"),
            vol.Required(OPT_PROBE_MAX_PLAUSIBLE, default=current[OPT_PROBE_MAX_PLAUSIBLE]): _box(60, 120, 1, "°C"),
        }
        if self.config_entry.data.get(CONF_OVEN_KIND) == OVEN_ENTITIES:
            fields.update(
                {
                    vol.Required(OPT_COMMAND_ORDER, default=current[OPT_COMMAND_ORDER]): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=list(ORDERS),
                            translation_key="command_order",
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    vol.Required(OPT_COMMAND_DELAY, default=current[OPT_COMMAND_DELAY]): _box(0, 30, 1, "s"),
                    vol.Required(OPT_READBACK_DELAY, default=current[OPT_READBACK_DELAY]): _box(5, 600, 5, "s"),
                }
            )
        return self.async_show_form(step_id="init", data_schema=vol.Schema(fields))
