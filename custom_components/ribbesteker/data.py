"""Integration-wide data in ``hass.data``."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN

if TYPE_CHECKING:
    from .coordinator import RibbeCoordinator
    from .recipe_store import RecipeStore


@dataclass
class RibbeData:
    """Shared by the whole integration, with or without a config entry loaded."""

    recipes: RecipeStore
    coordinator: RibbeCoordinator | None = None


DATA_KEY: HassKey[RibbeData] = HassKey(DOMAIN)


def get_coordinator(hass: HomeAssistant) -> RibbeCoordinator:
    data = hass.data.get(DATA_KEY)
    if data is None or data.coordinator is None:
        raise ServiceValidationError("Ribbesteker is not set up")
    return data.coordinator
