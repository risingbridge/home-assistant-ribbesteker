"""Buttons: start, done, oven set, skip, abort, reset."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import RibbeCoordinator
from .entity import RibbeEntity


@dataclass(frozen=True, kw_only=True)
class RibbeButtonDescription(ButtonEntityDescription):
    press: Callable[[RibbeCoordinator], None]


BUTTONS: tuple[RibbeButtonDescription, ...] = (
    RibbeButtonDescription(key="start", press=lambda c: c.start()),
    RibbeButtonDescription(key="confirm_step", press=lambda c: c.confirm()),
    RibbeButtonDescription(key="oven_set", press=lambda c: c.oven_set()),
    RibbeButtonDescription(key="skip_phase", press=lambda c: c.skip()),
    RibbeButtonDescription(key="abort", press=lambda c: c.abort()),
    RibbeButtonDescription(key="reset", press=lambda c: c.reset()),
)


async def async_setup_entry(
    hass: HomeAssistant, entry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator: RibbeCoordinator = entry.runtime_data
    async_add_entities(RibbeButton(coordinator, d) for d in BUTTONS)


class RibbeButton(RibbeEntity, ButtonEntity):
    entity_description: RibbeButtonDescription

    def __init__(self, coordinator: RibbeCoordinator, description: RibbeButtonDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    async def async_press(self) -> None:
        self.entity_description.press(self.coordinator)

    def _on_update(self) -> None:
        # A button's state is the last press time; nothing to update.
        return
