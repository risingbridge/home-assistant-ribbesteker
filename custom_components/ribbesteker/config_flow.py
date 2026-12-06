"""Config flow (probe, notifications) and options flow (installation settings)."""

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
    CONF_NAME,
    CONF_NOTIFY,
    CONF_PERSISTENT,
    CONF_PROBE,
    DEFAULT_NAME,
    DEFAULT_OPTIONS,
    DOMAIN,
    OPT_MAX_OVEN_TEMP,
    OPT_PROBE_MAX_PLAUSIBLE,
    OPT_PROBE_STALE_MINUTES,
    OPT_TURN_OFF_ON_ABORT,
    OPT_WAIT_FOR_CONFIRM,
)
from .core.recipe import MAX_OVEN_TEMP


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


def _probe_selector() -> selector.EntitySelector:
    return selector.EntitySelector(
        selector.EntitySelectorConfig(domain="sensor", device_class=SensorDeviceClass.TEMPERATURE)
    )


def _notify_schema(hass: HomeAssistant, data: dict[str, Any]) -> dict:
    return {
        vol.Optional(CONF_NOTIFY, default=data.get(CONF_NOTIFY, [])): _notify_selector(hass),
        vol.Optional(
            CONF_PERSISTENT, default=data.get(CONF_PERSISTENT, True)
        ): selector.BooleanSelector(),
    }


class RibbestekerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up Ribbesteker: a name, the core temperature probe and notifications."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(
                title=user_input[CONF_NAME],
                data=user_input,
                options=dict(DEFAULT_OPTIONS),
            )
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=DEFAULT_NAME): selector.TextSelector(),
                vol.Required(CONF_PROBE): _probe_selector(),
                **_notify_schema(self.hass, {}),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the probe or the notification targets."""
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            return self.async_update_reload_and_abort(
                entry, data_updates=user_input
            )
        schema = vol.Schema(
            {
                vol.Required(CONF_PROBE, default=entry.data[CONF_PROBE]): _probe_selector(),
                **_notify_schema(self.hass, dict(entry.data)),
            }
        )
        return self.async_show_form(step_id="reconfigure", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> RibbestekerOptionsFlow:
        return RibbestekerOptionsFlow()


class RibbestekerOptionsFlow(OptionsFlowWithReload):
    """Installation settings. Everything about the food is in the recipe."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        current = {**DEFAULT_OPTIONS, **self.config_entry.options}
        schema = vol.Schema(
            {
                vol.Required(
                    OPT_WAIT_FOR_CONFIRM, default=current[OPT_WAIT_FOR_CONFIRM]
                ): selector.BooleanSelector(),
                vol.Required(
                    OPT_TURN_OFF_ON_ABORT, default=current[OPT_TURN_OFF_ON_ABORT]
                ): selector.BooleanSelector(),
                vol.Required(
                    OPT_MAX_OVEN_TEMP, default=current[OPT_MAX_OVEN_TEMP]
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=50,
                        max=MAX_OVEN_TEMP,
                        step=5,
                        unit_of_measurement="°C",
                        mode=selector.NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(
                    OPT_PROBE_STALE_MINUTES, default=current[OPT_PROBE_STALE_MINUTES]
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=1, max=30, step=1, unit_of_measurement="min",
                        mode=selector.NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(
                    OPT_PROBE_MAX_PLAUSIBLE, default=current[OPT_PROBE_MAX_PLAUSIBLE]
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=60, max=120, step=1, unit_of_measurement="°C",
                        mode=selector.NumberSelectorMode.BOX,
                    )
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
