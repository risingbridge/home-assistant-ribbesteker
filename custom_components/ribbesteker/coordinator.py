"""The HA glue around the engine: probe, timers, storage, notifications, bus events.

The engine never reads the clock. This class does: it passes ``now`` into every
engine call, carries out the outputs, and calls ``tick`` at ``next_wakeup(now)``.

The oven: with oven control set up and switched on, an oven command goes to the
``OvenController``, which sets the oven and reads it back. Otherwise (no oven set up,
control switched off, or this oven cannot do the command) it becomes an instruction
to the user ("Set the oven to 90 °C, fan") and a pending oven change, which shows as
``attention`` until the user presses "Oven set" (or Done). If the oven does not follow,
the status is ``problem`` and the step becomes manual.

The clock: everything here reads ``self.now()``. That is the real time, except during
a dry run (``dry_run.py``), when it runs faster and the probe is simulated.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_UNIT_OF_MEASUREMENT,
    EVENT_HOMEASSISTANT_STOP,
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
from homeassistant.helpers.dispatcher import async_dispatcher_send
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
    ACTION_DONE,
    ACTION_OVEN_SET,
    ACTION_READING,
    CONF_EXTRA_PROBES,
    CONF_PROBE,
    CONF_PROBE_MANUAL,
    READING_MAX,
    READING_MIN,
    SETTABLE_PROBE_DOMAINS,
    COOK_STORAGE_KEY,
    COOK_STORAGE_VERSION,
    DOMAIN,
    ENTITY_UPDATE_COOLDOWN,
    EVENT_STEP,
    REFRESH_INTERVAL,
    HISTORY_MAX,
    HISTORY_STEP,
    SAVE_DELAY_SECONDS,
    SIGNAL_UPDATE,
    settings_from_options,
)
from .core.engine import CookError, Engine, Event, Output, SetOven, Snapshot, Status
from .core.probes import ProbeGroup, ProbeStatus
from .core.recipe import OvenMode, Recipe
from .core.recipe_schema import RecipeError
from .core.simulator import FoodModel
from .dry_run import AUTO_CONFIRM_AFTER, START_CORE, TICK_SECONDS, DryRun, food_k
from .notifications import Notifier, oven_text, reading_text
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
        self.settings = replace(
            settings_from_options(entry.options),
            probe_manual=bool(entry.data.get(CONF_PROBE_MANUAL, False)),
        )
        self.probe_entity: str = entry.data[CONF_PROBE]
        # All probes, the main one first. With several, the group works out the core.
        self.probe_entities: list[str] = list(
            dict.fromkeys([self.probe_entity, *entry.data.get(CONF_EXTRA_PROBES, [])])
        )
        self.probes = ProbeGroup(self.settings, self.probe_entities)
        self._probe_troubles: dict[str, ProbeStatus] = {}  # the ones the user was told about
        self._probes_since = dt_util.utcnow()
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

        # Core (and oven) readings of the current cook, for the panel's chart:
        # [epoch seconds, core °C or None, oven °C or None], at most one a minute.
        self.history: list[list[float | None]] = []
        self.history_id = 0  # changes when the history starts over
        self.dry_run: DryRun | None = None
        self._dry_run_unsub: CALLBACK_TYPE | None = None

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
        outputs = self._read_probe_now(now)
        outputs += self.engine.tick(now)
        self._unsubs += [
            async_track_state_change_event(self.hass, self.probe_entities, self._on_probe_changed),
            async_track_state_report_event(self.hass, self.probe_entities, self._on_probe_reported),
            async_track_time_interval(self.hass, self._on_refresh, REFRESH_INTERVAL),
            self.recipes.async_add_listener(self._on_recipes_changed),
            self.hass.bus.async_listen("mobile_app_notification_action", self._on_notification_action),
            self.hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, self._on_ha_stop),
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
        self._stop_dry_run_timer()
        await self._async_dry_run_oven_off()
        if self.oven is not None:
            self.oven.cancel()
        await self._store.async_save(self._stored_data())

    async def _on_ha_stop(self, _: HAEvent) -> None:
        # Home Assistant does not unload config entries when it stops, so
        # async_shutdown does not run on a restart.
        await self._async_dry_run_oven_off()

    async def _async_dry_run_oven_off(self) -> None:
        """Turn the oven off if a dry run is driving it, as stop_dry_run does.

        Nothing of a dry run is saved, so after a restart or reload nobody would
        know the oven was heating.
        """
        run = self.dry_run
        if self.oven is not None and run is not None and run.use_oven and self.engine.is_active:
            await self.oven.async_turn_off_now()

    async def _async_restore(self) -> None:
        data = await self._store.async_load()
        if data:
            self._apply_stored(data)

    def _apply_stored(self, data: dict[str, Any]) -> None:
        try:
            if data.get("engine"):
                self.engine = Engine.from_dict(data["engine"], self.settings)
        except (CookError, RecipeError, KeyError, ValueError, TypeError):
            _LOGGER.exception("The stored cook could not be restored; starting idle")
            self.engine = Engine(self.settings)
            return
        try:
            self.probes.restore(data.get("probes", {}))
        except (KeyError, ValueError, TypeError):
            _LOGGER.exception("The stored probe readings could not be restored")
            self.probes = ProbeGroup(self.settings, self.probe_entities)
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
        self.history = [list(p) for p in data.get("history", [])]
        self.history_id += 1

    def _stored_data(self) -> dict[str, Any]:
        if self.dry_run is not None:
            return self.dry_run.saved  # nothing of a dry run is saved
        return {
            "engine": self.engine.to_dict(),
            "probes": self.probes.to_dict(),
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
            "history": self.history,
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
        self.snapshot = self.engine.snapshot(self.now())
        for listener in list(self._listeners):
            listener()
        async_dispatcher_send(self.hass, SIGNAL_UPDATE)

    def now(self) -> datetime:
        """The cook's clock: real time, or the dry run's faster one."""
        real = dt_util.utcnow()
        return self.dry_run.now(real) if self.dry_run is not None else real

    # ======================================================================
    # Inputs
    # ======================================================================

    def _read_probe_now(self, now: datetime) -> list[Output]:
        """Read the probes' current state, at startup or after a dry run.

        Not with a manual probe: a helper's value is a reading only when it is entered,
        and the value standing now may be hours old.
        """
        if self.settings.probe_manual:
            return []
        # All of them before the engine hears of it: the first alone may not be the coldest.
        core: float | None = None
        for entity in self.probe_entities:
            value = self._combine(now, entity, probe_celsius(self.hass.states.get(entity)))
            core = value if value is not None else core
        return self.engine.update_probe(now, core)

    def _combine(self, now: datetime, entity: str, temp: float | None) -> float | None:
        """One probe's reading → the core temperature, or None if it says nothing new."""
        if len(self.probe_entities) == 1:
            return temp
        return self.probes.add(now, entity, temp, self.engine.probes_in_food)

    @callback
    def _on_probe_changed(self, event: HAEvent[EventStateChangedData]) -> None:
        old = event.data["old_state"]
        if self.settings.probe_manual and (old is None or old.state in (STATE_UNAVAILABLE, STATE_UNKNOWN)):
            return  # a helper being restored at startup, not a reading entered
        self._probe_reading(event.data["entity_id"], event.data["new_state"])

    @callback
    def _on_probe_reported(self, event: HAEvent[EventStateReportedData]) -> None:
        # The probe wrote the same value again. It is still a fresh reading.
        self._probe_reading(event.data["entity_id"], event.data["new_state"])

    @callback
    def _probe_reading(self, entity: str, state: State | None) -> None:
        if self.dry_run is not None:
            return  # the dry run has its own probe
        now = self.now()
        was_needed = self.engine.state.reading_needed_since is not None
        core = self._combine(now, entity, probe_celsius(state))
        self._handle(now, self.engine.update_probe(now, core))
        if was_needed and self.engine.state.reading_needed_since is None:
            self.notifier.reading_done()

    def probe_list(self) -> list[dict[str, Any]]:
        """Each probe's reading and status, when there are several."""
        if len(self.probe_entities) == 1 or self.dry_run is not None:
            return []
        now = self.now()
        coldest = self.probes.coldest(now)
        result = []
        for entity, status in self.probes.statuses(now).items():
            temp = self.probes.reading(entity)
            result.append(
                {
                    "entity": entity,
                    "name": self._probe_name(entity),
                    "temperature": round(temp, 1) if temp is not None else None,
                    "status": status.value,
                    "used": entity == coldest,
                }
            )
        return result

    def set_probe_trusted(self, entity: str, trusted: bool) -> None:
        """The user sets one of several probes aside, or takes it back into use."""
        if self.dry_run is not None:
            raise ServiceValidationError("Not during a dry run: it has its own probe")
        if len(self.probe_entities) == 1:
            raise ServiceValidationError("There is only one probe, so it is always used")
        if entity not in self.probe_entities:
            raise ServiceValidationError(f"Not one of the probes: {entity}")
        if trusted == (entity not in self.probes.ignored):
            return
        now = self.now()
        try:
            core = self.probes.set_ignored(now, entity, not trusted)
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        if trusted:
            self._fire({"type": "probe_back", "probe": entity})
        else:
            self._fire(
                {"type": "probe_set_aside", "probe": entity, "reason": ProbeStatus.IGNORED.value}
            )
        outputs = self.engine.update_probe(now, core) if core is not None else []
        self._handle(now, outputs, important=True)

    def _probe_name(self, entity: str) -> str:
        state = self.hass.states.get(entity)
        return state.name if state is not None else entity

    def _check_probes(self, now: datetime) -> None:
        """Tell the user about a probe that is set aside while others carry on.

        When none is left the engine warns, as with a single probe.
        """
        troubles: dict[str, ProbeStatus] = {}
        if len(self.probe_entities) > 1 and self.dry_run is None and self.engine.probes_in_food:
            statuses = self.probes.statuses(now)
            if ProbeStatus.OK in statuses.values():
                troubles = {e: s for e, s in statuses.items() if s != ProbeStatus.OK}
                # After a restart the probes get a while to report.
                if now - self._probes_since < self.settings.fresh_for:
                    troubles = {
                        e: s for e, s in troubles.items() if s != ProbeStatus.NO_READING
                    }
            else:
                troubles = dict(self._probe_troubles)
        # The user knows about the ones they set aside themselves.
        ignored = self.probes.ignored
        troubles = {e: s for e, s in troubles.items() if e not in ignored}
        for entity in self._probe_troubles.keys() - troubles.keys():
            self.notifier.probe_back(entity)
            if entity not in ignored:
                self._fire({"type": "probe_back", "probe": entity})
        for entity, status in troubles.items():
            if self._probe_troubles.get(entity) != status:
                self.notifier.probe_trouble(
                    entity, self._probe_name(entity), status, self.engine.recipe
                )
                self._fire({"type": "probe_set_aside", "probe": entity, "reason": status.value})
        self._probe_troubles = troubles

    @property
    def probe_settable(self) -> bool:
        """The probe is a helper whose value Ribbesteker can set (a manual probe)."""
        return self.probe_entity.split(".", 1)[0] in SETTABLE_PROBE_DOMAINS

    async def async_record_core(self, temperature: float) -> None:
        """A hand reading of the core: set the probe helper, which reports it back."""
        if not self.probe_settable:
            raise ServiceValidationError(
                f"The probe {self.probe_entity} is not a helper; it reports its own readings"
            )
        if self.dry_run is not None:
            raise ServiceValidationError("A dry run has its own simulated probe")
        if not READING_MIN <= temperature <= READING_MAX:
            raise ServiceValidationError(
                f"{temperature:g} °C is not a core temperature ({READING_MIN:g}–{READING_MAX:g} °C)"
            )
        domain = self.probe_entity.split(".", 1)[0]
        await self.hass.services.async_call(
            domain, "set_value", {"entity_id": self.probe_entity, "value": temperature}, blocking=True
        )

    @callback
    def _on_wakeup(self, _: datetime) -> None:
        self._wakeup_unsub = None
        self._wakeup_at = None
        now = self.now()
        self._handle(now, self.engine.tick(now))

    @callback
    def _on_refresh(self, _: datetime) -> None:
        if self.engine.is_active:
            now = self.now()
            self._handle(now, self.engine.tick(now))

    @callback
    def _on_recipes_changed(self) -> None:
        if self.selected_recipe_id not in self.recipes.recipes:
            self.selected_recipe_id = self.recipes.default_id
            self.selected_estimate = None
        self._handle(self.now(), [], important=True)

    # ======================================================================
    # Outputs
    # ======================================================================

    @callback
    def _handle(self, now: datetime, outputs: list[Output], important: bool = False) -> None:
        """Carry out engine outputs, then save, reschedule and update entities."""
        recipe = self.engine.recipe
        for output in outputs:
            if isinstance(output, SetOven):
                if self.dry_run is not None:
                    self.dry_run.oven.apply(output)
                # In a dry run the oven is only driven when asked; otherwise the
                # oven steps are instructions, as with a manual oven.
                if self.controls_oven and (self.dry_run is None or self.dry_run.use_oven):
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

        self._check_probes(now)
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
        self._record(now)
        if self.dry_run is None:
            self._store.async_delay_save(self._stored_data, 0 if important else SAVE_DELAY_SECONDS)
        self._schedule_wakeup(now)
        if important:
            self._debouncer.async_cancel()
            self._publish()
        else:
            self.hass.async_create_task(
                self._debouncer.async_call(), f"{DOMAIN} entity update", eager_start=True
            )

    @callback
    def _record(self, now: datetime) -> None:
        """Add a reading to the history, at most one per ``HISTORY_STEP``."""
        if not self.engine.is_active:
            return
        at = now.timestamp()
        if self.history and at - (self.history[-1][0] or 0) < HISTORY_STEP.total_seconds():
            return
        core = self.engine.tracker.latest(now)
        oven = self.oven_temperature
        self.history.append(
            [at, round(core, 1) if core is not None else None, round(oven, 1) if oven is not None else None]
        )
        del self.history[:-HISTORY_MAX]

    @property
    def oven_temperature(self) -> float | None:
        """The oven's own temperature sensor in °C, or the dry run's oven."""
        if self.dry_run is not None:
            return round(self.dry_run.oven.temp, 1)
        entity = self.oven_config.temperature
        return probe_celsius(self.hass.states.get(entity)) if entity else None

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
        if self.dry_run is not None:
            data = {**data, "dry_run": True}
        self.hass.bus.async_fire(EVENT_STEP, {"recipe": recipe.id if recipe else None, **data})

    @callback
    def _schedule_wakeup(self, now: datetime) -> None:
        # A dry run ticks every second instead (one cook minute at 60×).
        wakeup = self.engine.next_wakeup(now) if self.dry_run is None else None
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
        self._handle(self.now(), [], important=True)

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
        self._handle(self.now(), [], important=True)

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
        now = self.now()
        try:
            outputs = run(now)
        except CookError as err:
            # The engine may have moved on to a due phase before it refused.
            if err.outputs:
                self._handle(now, err.outputs, important=True)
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
        self._handle(self.now(), [], important=True)

    def select_estimate(self, estimate_id: str) -> None:
        self._require_idle()
        if not any(e.id == estimate_id for e in self.selected_recipe.estimates):
            raise ServiceValidationError(f"Unknown estimate: {estimate_id}")
        self.selected_estimate = estimate_id
        self._handle(self.now(), [], important=True)

    def set_start_time(self, start_time: datetime | None) -> None:
        self._require_idle()
        self.selected_start_time = start_time
        self._handle(self.now(), [], important=True)

    def start(
        self,
        recipe_id: str | None = None,
        start_time: datetime | None = None,
        estimate: str | None = None,
    ) -> None:
        self._require_idle()
        if self.dry_run is not None:
            raise ServiceValidationError("End the dry run first (reset)")
        recipe_id = recipe_id or self.selected_recipe_id
        try:
            recipe = self.recipes.get(recipe_id)
        except KeyError as err:
            raise ServiceValidationError(f"Unknown recipe: {recipe_id}") from err
        if estimate is None and recipe_id == self.selected_recipe_id:
            estimate = self.selected_estimate
        if start_time is None:
            start_time = self.selected_start_time
        self._start(recipe, start_time, estimate)

    def _start(self, recipe: Recipe, start_time: datetime | None, estimate: str | None) -> None:
        def run(now: datetime) -> list[Output]:
            outputs = self.engine.start(now, recipe, start_time=start_time, estimate=estimate)
            # A new cook replaces whatever the last one asked of the oven.
            self.oven_pending = None
            self.oven_failed = None
            self.notifier.oven_done()
            self.history = []
            self.history_id += 1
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
        self._handle(self.now(), [], important=True)

    def skip(self) -> None:
        self._command(self.engine.skip)

    def extend(self, minutes: float) -> None:
        self._command(lambda now: self.engine.extend(now, minutes))

    def abort(self) -> None:
        self._command(self.engine.abort)

    def reset(self) -> None:
        if self.dry_run is not None:
            self.stop_dry_run()
            return
        self._command(self.engine.reset)
        self.oven_pending = None
        self.oven_failed = None
        self.notifier.oven_done()
        self._handle(self.now(), [], important=True)

    # ======================================================================
    # Dry run (dry_run.py)
    # ======================================================================

    def start_dry_run(
        self,
        *,
        recipe_id: str | None = None,
        estimate: str | None = None,
        speed: float,
        start_in_minutes: float = 0,
        auto_confirm: bool = False,
        use_oven: bool = False,
    ) -> None:
        """Cook at ``speed`` times real time, with a simulated probe."""
        self._require_idle()
        if self.dry_run is not None:
            raise ServiceValidationError("A dry run is already running")
        if use_oven and self.oven is None:
            raise ServiceValidationError("No oven is set up for control")
        recipe_id = recipe_id or self.selected_recipe_id
        try:
            recipe = self.recipes.get(recipe_id)
        except KeyError as err:
            raise ServiceValidationError(f"Unknown recipe: {recipe_id}") from err
        if estimate is None and recipe_id == self.selected_recipe_id:
            estimate = self.selected_estimate
        try:
            k = food_k(recipe, estimate)
        except KeyError as err:
            raise ServiceValidationError(f"Unknown estimate: {estimate}") from err

        real = dt_util.utcnow()
        self.dry_run = DryRun(
            real_start=real,
            sim_start=real,
            speed=speed,
            auto_confirm=auto_confirm,
            use_oven=use_oven,
            food=FoodModel(k=k, core=START_CORE),
            saved=self._stored_data(),
        )
        self.engine = Engine(self.settings)  # no real probe readings in the dry run
        self.notifier.prefix = "Dry run: "
        start_time = real + timedelta(minutes=start_in_minutes) if start_in_minutes > 0 else None
        if start_time is None:
            first = recipe.first_cook_phase.oven
            if first is not None and first.heats:
                self.dry_run.preheat(SetOven(first.temp, first.mode))
        # The first reading, as a real probe would give before the start.
        self.engine.update_probe(real, self.dry_run.step(real, False))
        try:
            self._start(recipe, start_time, estimate)
        except ServiceValidationError:
            self.stop_dry_run()
            raise
        self._dry_run_unsub = async_track_time_interval(
            self.hass, self._on_dry_run_tick, timedelta(seconds=TICK_SECONDS)
        )

    @callback
    def _on_dry_run_tick(self, _: datetime) -> None:
        run = self.dry_run
        if run is None:
            return
        now = self.now()
        recipe = self.engine.recipe
        phase = self.engine.state.phase
        spec = recipe.phase(phase) if recipe is not None and recipe.has_phase(phase) else None
        food_in = spec is not None and not spec.before_start
        outputs = self.engine.update_probe(now, run.step(now, food_in))
        st = self.engine.state
        if run.auto_confirm and self.engine.is_active:
            if self.oven_pending is not None:
                self.oven_set()
            elif st.action_pending and st.action_since and now - st.action_since >= AUTO_CONFIRM_AFTER:
                outputs += self.engine.confirm(now)
        self._handle(now, outputs)
        if not self.engine.is_active:
            self._stop_dry_run_timer()  # done or aborted: the result stays until reset

    def _stop_dry_run_timer(self) -> None:
        if self._dry_run_unsub is not None:
            self._dry_run_unsub()
            self._dry_run_unsub = None

    def stop_dry_run(self) -> None:
        """End the dry run and bring back the cook state from before it."""
        run = self.dry_run
        if run is None:
            raise ServiceValidationError("No dry run is running")
        self._stop_dry_run_timer()
        if run.use_oven and self.oven is not None and self.engine.is_active:
            self.oven.cancel()
            self._send_oven(SetOven(None, OvenMode.OFF))
        self.dry_run = None
        self.notifier.prefix = ""
        self.notifier.dismiss_all()
        self.engine = Engine(self.settings)
        self.oven_pending = None
        self.oven_failed = None
        self.oven_sent = None
        self.oven_verified = False
        self._apply_stored(run.saved)
        now = self.now()
        self._handle(now, self._read_probe_now(now), important=True)

    # ======================================================================
    # Notification actions (companion app)
    # ======================================================================

    @callback
    def _on_notification_action(self, event: HAEvent) -> None:
        """"Done" and "Oven set" on a phone notification.

        The Done action names the phase it was sent for, so a late press never
        confirms a later step.
        """
        action = str(event.data.get("action", ""))
        try:
            if action == ACTION_OVEN_SET:
                if self.oven_pending is not None:
                    self.oven_set()
            elif action == ACTION_READING:
                reply = str(event.data.get("reply_text", "")).strip().replace(",", ".")
                reply = reply.removesuffix("°C").removesuffix("°").strip()
                try:
                    temperature = float(reply)
                except ValueError:
                    _LOGGER.warning("Not a core temperature: %r", event.data.get("reply_text"))
                    return
                self.hass.async_create_task(
                    self._async_record_from_phone(temperature), f"{DOMAIN} record reading"
                )
            elif action.startswith(ACTION_DONE + ":"):
                phase = action.removeprefix(ACTION_DONE + ":")
                if self.engine.state.phase == phase and self.engine.state.action_pending:
                    self._command(self.engine.confirm)
                else:
                    _LOGGER.debug("Ignored a late notification action for %s", phase)
        except ServiceValidationError as err:
            _LOGGER.debug("Notification action %s ignored: %s", action, err)

    async def _async_record_from_phone(self, temperature: float) -> None:
        try:
            await self.async_record_core(temperature)
        except ServiceValidationError as err:
            _LOGGER.warning("Could not record the core temperature: %s", err)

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
        if self.snapshot.reading_needed:
            spec_name = self.snapshot.phase_name
            parts.append(reading_text(spec_name, self.snapshot.next_phase_at))
        return " ".join(parts) or None
