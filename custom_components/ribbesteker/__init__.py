"""Ribbesteker: guides a slow-roasted Norwegian ribbe (NRK's langtidsstekt ribbe).

The cooking logic lives in the ``core`` package, which does not import Home
Assistant. This package is the glue: config entry, entities, services, the recipe
store and the websocket API.
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, PLATFORMS, SIGNAL_UPDATE
from .coordinator import RibbeCoordinator
from .data import DATA_KEY, RibbeData
from .panel import async_register_panel
from .recipe_store import RecipeStore
from .services import async_register_services
from .websocket_api import async_register_websocket_commands

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type RibbeConfigEntry = ConfigEntry[RibbeCoordinator]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    recipes = RecipeStore(hass)
    await recipes.async_load()
    hass.data[DATA_KEY] = RibbeData(recipes)
    async_register_services(hass)
    async_register_websocket_commands(hass)
    await async_register_panel(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: RibbeConfigEntry) -> bool:
    data = hass.data[DATA_KEY]
    coordinator = RibbeCoordinator(hass, entry, data.recipes)
    await coordinator.async_setup()
    entry.runtime_data = coordinator
    data.coordinator = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    async_dispatcher_send(hass, SIGNAL_UPDATE)  # the panel's live view
    return True


async def async_unload_entry(hass: HomeAssistant, entry: RibbeConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_shutdown()
        hass.data[DATA_KEY].coordinator = None
        async_dispatcher_send(hass, SIGNAL_UPDATE)
    return unloaded
