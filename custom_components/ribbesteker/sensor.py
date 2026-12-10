"""Sensors. ``sensor.ribbe_status`` is the one to build automations on (PLAN.md §3)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import RibbeCoordinator, probe_celsius
from .core.engine import Status
from .core.recipe import DONE, OvenMode
from .entity import RibbeEntity

MAX_TEXT = 255


@dataclass(frozen=True, kw_only=True)
class RibbeSensorDescription(SensorEntityDescription):
    value: Callable[[RibbeCoordinator], Any]
    attributes: Callable[[RibbeCoordinator], dict[str, Any]] | None = None


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _status_attributes(c: RibbeCoordinator) -> dict[str, Any]:
    s = c.snapshot
    return {
        "urgent": c.urgent,
        "action": c.action_text,
        "oven_change": c.oven_pending is not None,
        "alerts": c.alerts,
        "phase": s.phase,
        "phase_name": s.phase_name,
        "recipe": s.recipe_id,
        "recipe_name": s.recipe_name,
        "since": _iso(c.status_since),
        "next_step_at": _iso(s.next_phase_at),
        "predicted_finish": _iso(s.predicted_finish),
        "dry_run": c.dry_run is not None,
        "reading_needed": s.reading_needed,
    }


def _phase_attributes(c: RibbeCoordinator) -> dict[str, Any]:
    s = c.snapshot
    return {
        "phase": s.phase,
        "started_at": _iso(s.phase_started_at),
        "ends_at": _iso(s.next_phase_at),
        "awaiting_confirm": s.awaiting_confirm,
        "checkpoint_core": s.checkpoint_core,
        "durations": {k: v.total_seconds() / 60 for k, v in s.durations.items()},
        "extensions": {k: v.total_seconds() / 60 for k, v in s.extensions.items()},
        "timeline": [
            {
                "phase": e.phase,
                "name": e.name,
                "start": _iso(e.start),
                "end": _iso(e.end),
                "status": e.status,
            }
            for e in s.timeline
        ],
    }


def _target_oven(c: RibbeCoordinator) -> float | None:
    oven = c.snapshot.oven
    if oven is None or oven.mode == OvenMode.OFF:
        return None
    return oven.temp


def _oven_temperature(c: RibbeCoordinator) -> float | None:
    """The oven's own temperature sensor, if one is set up, in °C."""
    entity = c.oven_config.temperature
    return probe_celsius(c.hass.states.get(entity)) if entity else None


def _next_step(c: RibbeCoordinator) -> str | None:
    s = c.snapshot
    recipe = c.engine.recipe
    if s.next_phase is None or recipe is None:
        return None
    if s.next_phase == DONE:
        text = "Ready to serve"
    else:
        spec = recipe.phase(s.next_phase)
        text = spec.action.text if spec.action is not None else spec.name
    return text[:MAX_TEXT]


SENSORS: tuple[RibbeSensorDescription, ...] = (
    RibbeSensorDescription(
        key="status",
        device_class=SensorDeviceClass.ENUM,
        options=[status.value for status in Status],
        value=lambda c: c.status.value,
        attributes=_status_attributes,
    ),
    RibbeSensorDescription(
        key="phase",
        value=lambda c: c.snapshot.phase_name[:MAX_TEXT],
        attributes=_phase_attributes,
    ),
    RibbeSensorDescription(
        key="target_oven_temp",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value=_target_oven,
        attributes=lambda c: {
            "mode": c.snapshot.oven.mode.value if c.snapshot.oven else None,
            "control": (
                "manual" if not c.controls_oven else c.oven.state if c.oven else "manual"
            ),
            "last_error": c.oven.last_error if c.oven else None,
            "oven_temperature": _oven_temperature(c),
        },
    ),
    RibbeSensorDescription(
        key="core_temp",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value=lambda c: c.snapshot.core,
        attributes=lambda c: {"probes": c.probe_list()},
    ),
    RibbeSensorDescription(
        key="expected_core_temp",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value=lambda c: c.snapshot.expected_core,
    ),
    RibbeSensorDescription(
        key="core_rate",
        native_unit_of_measurement="°C/h",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value=lambda c: c.snapshot.core_rate,
        attributes=lambda c: {"core_target_eta": _iso(c.snapshot.core_eta)},
    ),
    RibbeSensorDescription(
        key="next_step",
        value=_next_step,
    ),
    RibbeSensorDescription(
        key="next_step_at",
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda c: c.snapshot.next_phase_at,
    ),
    RibbeSensorDescription(
        key="predicted_finish",
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda c: c.snapshot.predicted_finish,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator: RibbeCoordinator = entry.runtime_data
    async_add_entities(RibbeSensor(coordinator, d) for d in SENSORS)


class RibbeSensor(RibbeEntity, SensorEntity):
    entity_description: RibbeSensorDescription

    def __init__(self, coordinator: RibbeCoordinator, description: RibbeSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value(self.coordinator)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attributes is None:
            return None
        return self.entity_description.attributes(self.coordinator)
