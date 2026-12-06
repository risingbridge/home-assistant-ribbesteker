"""The planned start time: when the food goes in. Empty means start now."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.datetime import DateTimeEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import RibbeCoordinator
from .entity import RibbeEntity


async def async_setup_entry(
    hass: HomeAssistant, entry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator: RibbeCoordinator = entry.runtime_data
    async_add_entities([StartTime(coordinator)])


class StartTime(RibbeEntity, DateTimeEntity):
    """Before a cook: the start time for the next one. During a cook: its start time."""

    def __init__(self, coordinator: RibbeCoordinator) -> None:
        super().__init__(coordinator, "start_time")

    @property
    def native_value(self) -> datetime | None:
        c = self.coordinator
        if c.engine.is_active:
            return c.engine.state.start_time
        return c.selected_start_time

    async def async_set_value(self, value: datetime) -> None:
        self.coordinator.set_start_time(value)
