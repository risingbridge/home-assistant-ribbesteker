"""Simple on/off versions of the status: action required, off track."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import RibbeCoordinator
from .entity import RibbeEntity


async def async_setup_entry(
    hass: HomeAssistant, entry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator: RibbeCoordinator = entry.runtime_data
    async_add_entities([ActionRequired(coordinator), OffTrack(coordinator)])


class ActionRequired(RibbeEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator: RibbeCoordinator) -> None:
        super().__init__(coordinator, "action_required")

    @property
    def is_on(self) -> bool:
        c = self.coordinator
        return c.engine.is_active and (
            c.oven_pending is not None
            or c.engine.state.action_pending
            or c.engine.state.reading_needed_since is not None
        )

    @property
    def extra_state_attributes(self) -> dict[str, str | bool | None]:
        return {"action": self.coordinator.action_text, "urgent": self.coordinator.urgent}


class OffTrack(RibbeEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator: RibbeCoordinator) -> None:
        super().__init__(coordinator, "off_track")

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.alerts)

    @property
    def extra_state_attributes(self) -> dict[str, list[str]]:
        return {"alerts": self.coordinator.alerts}
