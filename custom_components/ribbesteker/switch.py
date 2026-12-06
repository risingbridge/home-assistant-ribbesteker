"""switch.ribbe_oven_control: let Ribbesteker set the oven, or do it by hand."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import RibbeCoordinator
from .entity import RibbeEntity


async def async_setup_entry(
    hass: HomeAssistant, entry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator: RibbeCoordinator = entry.runtime_data
    if coordinator.oven is not None:  # only with an oven set up for control
        async_add_entities([OvenControl(coordinator)])


class OvenControl(RibbeEntity, SwitchEntity):
    """On: oven commands go to the oven. Off: you are told what to set."""

    _attr_icon = "mdi:stove"

    def __init__(self, coordinator: RibbeCoordinator) -> None:
        super().__init__(coordinator, "oven_control")

    @property
    def is_on(self) -> bool:
        return self.coordinator.oven_control_enabled

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        oven = self.coordinator.oven
        return {
            "state": oven.state if oven else None,
            "last_error": oven.last_error if oven else None,
            "kind": self.coordinator.oven_config.kind,
        }

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.coordinator.set_oven_control(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.coordinator.set_oven_control(False)
