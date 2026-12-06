"""The HA glue around the engine: probe, timers, storage, notifications, bus events.

The engine never reads the clock. This class does: it passes ``now`` into every
engine call, carries out the outputs, and calls ``tick`` at ``next_wakeup()``.

The oven: with oven control set up and switched on, an oven command goes to the
``OvenController``, which sets the oven and reads it back. Otherwise (no oven set up,
control switched off, or this oven cannot do the command) it becomes an instruction
to the user ("Set the oven to 90 °C, fan") and a pending oven change, which shows as
``attention`` until the user presses "Oven set" (or Done). If the oven does not follow,
the status is ``problem`` and the step becomes manual.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_UNIT_OF_MEASUREMENT,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    UnitOfTemperature,
)
from homeassistant.core import (
    CALLBACK_TYPE,
    Event as HAEvent,
    EventStateChangedData,
    EventStateReportedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.event import (
    async_track_point_in_utc_time,
    async_track_state_change_event,
    async_track_state_report_event,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import TemperatureConverter

from .const import (
    CONF_PROBE,
    COOK_STORAGE_KEY,
    COOK_STORAGE_VERSION,
    DOMAIN,
    ENTITY_UPDATE_COOLDOWN,
    EVENT_STEP,
    REFRESH_INTERVAL,
    SAVE_DELAY_SECONDS,
    settings_from_options,
)
from .core.engine import CookError, Engine, Event, Output, SetOven, Snapshot, Status
from .core.recipe import OvenMode, Recipe
from .core.recipe_schema import RecipeError
from .notifications import Notifier, oven_text
from .oven import OvenConfig, OvenController
from .recipe_store import RecipeStore

_LOGGER = logging.getLogger(__name__)

# Shown in the status attributes and off_track while the oven does not follow.
ALERT_OVEN_NOT_FOLLOWING = "oven_not_following"

# Statuses that a pending manual oven change turns into "attention".
_OVEN_ATTENTION = {Status.SCHEDULED, Status.PREPARING, Status.COOKING, Status.RESTING}


def probe_celsius(state: State | None) -> float | None:
    """The probe's value in °C, or None if it is unavailable or not a number."""
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return None
    try:
        value = float(state.state)
    except ValueError:
        return None
    unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
    if unit in (UnitOfTemperature.FAHRENHEIT, UnitOfTemperature.KELVIN):
        value = TemperatureConverter.convert(value, unit, UnitOfTemperature.CELSIUS)
    return value


def _oven_out(command: SetOven | None) -> dict[str, Any] | None:
    if command is None:
        return None
    return {"temp": command.temp, "mode": command.mode.value}


def _oven_in(data: dict[str, Any] | None) -> SetOven | None:
    if not data:
        return None
    return SetOven(data.get("temp"), OvenMode(data["mode"]))


class RibbeCoordinator:
    """Owns the engine for one config entry."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, recipes: RecipeStore) -> None:
        self.hass = hass
        self.entry = entry
        self.recipes = recipes
        self.settings = settings_from_options(entry.options)
        self.probe_entity: str = entry.data[CONF_PROBE]
        self.engine = Engine(self.settings)
        self.notifier = Notifier(hass, entry.data)

        # Manual oven: the last oven command the user has not yet said is done.
        self.oven_pending: SetOven | None = None
        # Oven control.
        self.oven_config = OvenConfig.from_entry(entry.data, entry.options)
        self.oven: OvenController | None = (
            OvenController(hass, self.oven_config, self._on_oven_result)
            if self.oven_config.controllable
            else None
        )
        self.oven_control_enabled = True  # switch.ribbe_oven_control
        self.oven_sent: SetOven | None = None  # the last command sent to the oven
        self.oven_verified = False  # ... and the oven showed it
        self.oven_failed: str | None = None  # why the oven did not follow
        # What the next start uses, set through the select and datetime entities.
        self.selected_recipe_id: str = recipes.default_id
        self.selected_estimate: str | None = None
        self.selected_start_time: datetime | None = None

        self.status: Status = Status.IDLE
        self.urgent = False
        self.status_since: datetime = dt_util.utcnow()
        self.snapshot: Snapshot = self.engine.snapshot(self.status_since)

        self._store: Store[dict[str, Any]] = Store(hass, COOK_STORAGE_VERSION, COOK_STORAGE_KEY)
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[CALLBACK_TYPE] = []
        self._wakeup_unsub: CALLBACK_TYPE | None = None
        self._wakeup_at: datetime | None = None
        self._debouncer: Debouncer[None] = Debouncer(
            hass,
            _LOGGER,
            cooldown=ENTITY_UPDATE_COOLDOWN.total_seconds(),
            immediate=True,
            function=self._publish,
        )

    # ======================================================================
    # Life cycle
    # ======================================================================

    async def async_setup(self) -> None:
        await self._async_restore()
        now = dt_util.utcnow()
        # Read the probe once, then catch up on whatever happened while HA was down.
        outputs = self.engine.update_probe(now, probe_celsius(self.hass.states.get(self.probe_entity)))
        outputs += self.engine.tick(now)
        self._unsubs += [
            async_track_state_change_event(self.hass, self.probe_entity, self._on_probe_changed),
            async_track_state_report_event(self.hass, self.probe_entity, self._on_probe_reported),
            async_track_time_interval(self.hass, self._on_refresh, REFRESH_INTERVAL),
            self.recipes.async_add_listener(self._on_recipes_changed),
        ]
        self._handle(now, outputs, important=True)
        # A command sent before the restart may not have been checked.
        if (
            self.controls_oven
            and self.engine.is_active
            and self.oven_failed is None
            and not any(isinstance(o, SetOven) for o in outputs)
        ):
            command = self.engine.current_oven_command()
            if command is not None and (command != self.oven_sent or not self.oven_verified):
                self._send_oven(command)

    async def async_shutdown(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        if self._wakeup_unsub is not None:
            self._wakeup_unsub()
            self._wakeup_unsub = None
        self._debouncer.async_shutdown()
        if self.oven is not None:
            self.oven.cancel()
        await self._store.async_save(self._stored_data())

    async def _async_restore(self) -> None:
        data = await self._store.async_load()
        if not data:
            return
        try:
            if data.get("engine"):
                self.engine = Engine.from_dict(data["engine"], self.settings)
        except (CookError, RecipeError, KeyError, ValueError, TypeError):
            _LOGGER.exception("The stored cook could not be restored; starting idle")
            self.engine = Engine(self.settings)
            return
        self.oven_pending = _oven_in(data.get("oven_pending"))
        oven = data.get("oven", {})
        self.oven_control_enabled = bool(oven.get("control", True))
        self.oven_sent = _oven_in(oven.get("sent"))
        self.oven_verified = bool(oven.get("verified", False))
        self.oven_failed = oven.get("failed")
        selected = data.get("selected", {})
        if selected.get("recipe") in self.recipes.recipes:
            self.selected_recipe_id = selected["recipe"]
        self.selected_estimate = selected.get("estimate")
        start = selected.get("start_time")
        self.selected_start_time = dt_util.parse_datetime(start) if start else None

    def _stored_data(self) -> dict[str, Any]:
        return {
            "engine": self.engine.to_dict(),
            "oven_pending": _oven_out(self.oven_pending),
            "oven": {
                "control": self.oven_control_enabled,
                "sent": _oven_out(self.oven_sent),
                "verified": self.oven_verified,
                "failed": self.oven_failed,
            },
            "selected": {
                "recipe": self.selected_recipe_id,
                "estimate": self.selected_estimate,
                "start_time": (
                    self.selected_start_time.isoformat() if self.selected_start_time else None
                ),
            },
        }

    # ======================================================================
    # Listeners for entities
    # ======================================================================

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        self._listeners.append(listener)

        def remove() -> None:
            self._listeners.remove(listener)

        return remove

    @callback
    def _publish(self) -> None:
        self.snapshot = self.engine.snapshot(dt_util.utcnow())
        for listener in list(self._listeners):
            listener()

    # ======================================================================
    # Inputs
    # ======================================================================

    @callback
    def _on_probe_changed(self, event: HAEvent[EventStateChangedData]) -> None:
        self._probe_reading(event.data["new_state"])

    @callback
    def _on_probe_reported(self, event: HAEvent[EventStateReportedData]) -> None:
        # The probe wrote the same value again. It is still a fresh reading.
        self._probe_reading(event.data["new_state"])

    @callback
    def _probe_reading(self, state: State | None) -> None:
        now = dt_util.utcnow()
        self._handle(now, self.engine.update_probe(now, probe_celsius(state)))

    @callback
    def _on_wakeup(self, _: datetime) -> None:
        self._wakeup_unsub = None
        self._wakeup_at = None
        now = dt_util.utcnow()
        self._handle(now, self.engine.tick(now))

    @callback
    def _on_refresh(self, _: datetime) -> None:
        if self.engine.is_active:
            now = dt_util.utcnow()
            self._handle(now, self.engine.tick(now))

    @callback
    def _on_recipes_changed(self) -> None:
        if self.selected_recipe_id not in self.recipes.recipes:
            self.selected_recipe_id = self.recipes.default_id
            self.selected_estimate = None
        self._handle(dt_util.utcnow(), [], important=True)

    # ======================================================================
    # Outputs
    # ======================================================================

    @callback
    def _handle(self, now: datetime, outputs: list[Output], important: bool = False) -> None:
        """Carry out engine outputs, then save, reschedule and update entities."""
        recipe = self.engine.recipe
        for output in outputs:
            if isinstance(output, SetOven):
                if self.controls_oven:
                    self._send_oven(output)
                else:
                    self.oven_pending = output
                    self.notifier.oven(output, recipe)
                self._fire(
                    {"type": "set_oven", "temp": output.temp, "mode": output.mode.value,
                     "text": oven_text(output)}
                )
            else:
                self.notifier.event(output, recipe, self.settings)
                self._fire(self._event_data(output, recipe))

        status, urgent = self.engine.status()
        if self.oven_failed is not None and self.engine.is_active:
            status = Status.PROBLEM
        elif self.oven_pending is not None and status in _OVEN_ATTENTION:
            status = Status.ATTENTION
        if status != self.status or urgent != self.urgent:
            if status != self.status:
                self.status_since = now
            self.status, self.urgent = status, urgent
            important = True

        important = important or bool(outputs)
        self._store.async_delay_save(self._stored_data, 0 if important else SAVE_DELAY_SECONDS)
        self._schedule_wakeup(now)
        if important:
            self._debouncer.async_cancel()
            self._publish()
        else:
            self.hass.async_create_task(
                self._debouncer.async_call(), f"{DOMAIN} entity update", eager_start=True
            )

    def _event_data(self, event: Event, recipe: Recipe | None) -> dict[str, Any]:
        phase_name = (
            recipe.phase(event.phase).name
            if recipe is not None and recipe.has_phase(event.phase)
            else event.phase
        )
        data: dict[str, Any] = {
            "type": event.kind.value,
            "at": event.at.isoformat(),
            "phase": event.phase,
            "phase_name": phase_name,
        }
        if event.action is not None:
            data["action"] = event.action
        if event.alert is not None:
            data["alert"] = event.alert.value
        data.update(event.data)
        return data

    @callback
    def _fire(self, data: dict[str, Any]) -> None:
        recipe = self.engine.recipe
        self.hass.bus.async_fire(EVENT_STEP, {"recipe": recipe.id if recipe else None, **data})

    @callback
    def _schedule_wakeup(self, now: datetime) -> None:
        wakeup = self.engine.next_wakeup()
        if wakeup is not None:
            wakeup = max(wakeup, now)
        if wakeup == self._wakeup_at:
            return
        if self._wakeup_unsub is not None:
            self._wakeup_unsub()
            self._wakeup_unsub = None
        self._wakeup_at = wakeup
        if wakeup is not None:
            self._wakeup_unsub = async_track_point_in_utc_time(self.hass, self._on_wakeup, wakeup)

    # ======================================================================
    # Oven control
    # ======================================================================

    @property
    def controls_oven(self) -> bool:
        return self.oven is not None and self.oven_control_enabled

    @callback
    def _send_oven(self, command: SetOven) -> None:
        assert self.oven is not None
        was_on = self.oven_sent is not None and self.oven_sent.mode != OvenMode.OFF
        self.oven_sent = command
        self.oven_verified = False
        self.oven_failed = None
        if self.oven_pending is not None:
            self.oven_pending = None
            self.notifier.oven_done()
        self.oven.apply(command, was_on)

    @callback
    def _on_oven_result(self, command: SetOven, ok: bool, error: str | None, manual: bool) -> None:
        if command != self.oven_sent:
            return  # an older command, replaced since
        recipe = self.engine.recipe
        if ok:
            self.oven_verified = True
            self.oven_failed = None
            self._fire({"type": "oven_set", "temp": command.temp, "mode": command.mode.value})
        elif manual:
            # This oven cannot do it (e.g. no way to turn it off): the user does it.
            self.oven_pending = command
            self.notifier.oven(command, recipe)
        else:
            self.oven_failed = error or "the oven did not follow"
            self.oven_pending = command
            self.notifier.oven_failed(command, self.oven_failed, recipe)
            self._fire(
                {"type": "oven_failed", "temp": command.temp, "mode": command.mode.value,
                 "error": self.oven_failed, "text": oven_text(command)}
            )
        self._handle(dt_util.utcnow(), [], important=True)

    def set_oven_control(self, enabled: bool) -> None:
        """switch.ribbe_oven_control: hand the oven to the user, or take it back."""
        if self.oven is None:
            raise ServiceValidationError("No oven is set up for control")
        self.oven_control_enabled = enabled
        command = self.engine.current_oven_command() if self.engine.is_active else None
        if enabled:
            if command is not None:
                self._send_oven(command)
        else:
            self.oven.cancel()
            self.oven_failed = None
            if command is not None and not self.oven_verified and self.oven_pending is None:
                self.oven_pending = command
                self.notifier.oven(command, self.engine.recipe)
        self._handle(dt_util.utcnow(), [], important=True)

    @property
    def alerts(self) -> list[str]:
        """Active alerts: the engine's, and the oven's own."""
        alerts = sorted(a.value for a in self.snapshot.alerts)
        if self.oven_failed is not None and self.engine.is_active:
            alerts.append(ALERT_OVEN_NOT_FOLLOWING)
        return alerts

    # ======================================================================
    # Commands (services, buttons, entities)
    # ======================================================================

    def _command(self, run: Callable[[datetime], list[Output]]) -> None:
        now = dt_util.utcnow()
        try:
            outputs = run(now)
        except CookError as err:
            raise ServiceValidationError(str(err)) from err
        self._handle(now, outputs, important=True)

    @property
    def selected_recipe(self) -> Recipe:
        return self.recipes.get(self.selected_recipe_id)

    @property
    def cook_recipe(self) -> Recipe:
        """The recipe of the running cook, or else the one selected for the next."""
        if self.engine.is_active and self.engine.recipe is not None:
            return self.engine.recipe
        return self.selected_recipe

    def _require_idle(self) -> None:
        if self.engine.is_active:
            raise ServiceValidationError("Not while a cook is running")

    def select_recipe(self, recipe_id: str) -> None:
        self._require_idle()
        if recipe_id not in self.recipes.recipes:
            raise ServiceValidationError(f"Unknown recipe: {recipe_id}")
        if recipe_id != self.selected_recipe_id:
            self.selected_recipe_id = recipe_id
            self.selected_estimate = None
        self._handle(dt_util.utcnow(), [], important=True)

    def select_estimate(self, estimate_id: str) -> None:
        self._require_idle()
        if not any(e.id == estimate_id for e in self.selected_recipe.estimates):
            raise ServiceValidationError(f"Unknown estimate: {estimate_id}")
        self.selected_estimate = estimate_id
        self._handle(dt_util.utcnow(), [], important=True)

    def set_start_time(self, start_time: datetime | None) -> None:
        self._require_idle()
        self.selected_start_time = start_time
        self._handle(dt_util.utcnow(), [], important=True)

    def start(
        self,
        recipe_id: str | None = None,
        start_time: datetime | None = None,
        estimate: str | None = None,
    ) -> None:
        self._require_idle()
        recipe_id = recipe_id or self.selected_recipe_id
        try:
            recipe = self.recipes.get(recipe_id)
        except KeyError as err:
            raise ServiceValidationError(f"Unknown recipe: {recipe_id}") from err
        if estimate is None and recipe_id == self.selected_recipe_id:
            estimate = self.selected_estimate
        if start_time is None:
            start_time = self.selected_start_time

        def run(now: datetime) -> list[Output]:
            outputs = self.engine.start(now, recipe, start_time=start_time, estimate=estimate)
            # A new cook replaces whatever the last one asked of the oven.
            self.oven_pending = None
            self.oven_failed = None
            self.notifier.oven_done()
            return outputs

        self._command(run)
        self.selected_recipe_id = recipe.id
        self.selected_estimate = self.engine.state.estimate
        self.selected_start_time = None
        self._publish()

    def confirm(self) -> None:
        """Done: a pending oven change first, else the current step's action."""
        if self.oven_pending is not None:
            self.oven_set()
            return
        if not self.engine.state.action_pending:
            raise ServiceValidationError("Nothing is waiting to be done")
        self._command(self.engine.confirm)

    def oven_set(self) -> None:
        """The user has set the oven as asked."""
        if self.oven_pending is None:
            raise ServiceValidationError("No oven change is waiting")
        if self.oven_pending == self.oven_sent:
            self.oven_verified = True  # the user did what the controller could not
        self.oven_pending = None
        self.oven_failed = None
        self.notifier.oven_done()
        self._handle(dt_util.utcnow(), [], important=True)

    def skip(self) -> None:
        self._command(self.engine.skip)

    def extend(self, minutes: float) -> None:
        self._command(lambda now: self.engine.extend(now, minutes))

    def abort(self) -> None:
        self._command(self.engine.abort)

    def reset(self) -> None:
        self._command(self.engine.reset)
        self.oven_pending = None
        self.oven_failed = None
        self.notifier.oven_done()
        self._handle(dt_util.utcnow(), [], important=True)

    # ======================================================================
    # Values for entities
    # ======================================================================

    @property
    def action_text(self) -> str | None:
        """What the user should do now, oven change included."""
        parts = []
        if self.oven_pending is not None:
            parts.append(oven_text(self.oven_pending))
        action = self.snapshot.pending_action
        if action is not None:
            parts.append(action.text)
        return " ".join(parts) or None
