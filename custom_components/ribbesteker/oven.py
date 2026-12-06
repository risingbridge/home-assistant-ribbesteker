"""Drives the oven through the entities (or the script) the user picked (PLAN.md §2).

No brand-specific code. The oven is made of roles, each an entity the user chose:

| Role         | Domains                                           |
|--------------|---------------------------------------------------|
| setpoint     | number, input_number, climate, water_heater       |
| mode         | select, input_select (mapped: conventional, fan, off) |
| power        | switch, input_boolean, climate, water_heater      |
| start / stop | button, input_button (instead of power)           |
| temperature  | sensor (shown, not used for checks yet)           |
| ready        | binary_sensor: "remote control enabled"           |

Or a script, called with ``temperature`` and ``mode`` as variables.

A command is turned into service calls in the configured order (``plan_steps``), with a
short delay between them. After the read-back delay the entities are checked. On a
mismatch the command is sent once more; if it still does not match, the coordinator is
told the oven did not follow, and that step becomes manual.

Safety: nothing here sets more than ``MAX_OVEN_TEMP``, and there is no grill mode to map.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from homeassistant.const import ATTR_TEMPERATURE, ATTR_UNIT_OF_MEASUREMENT, UnitOfTemperature
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later
from homeassistant.util.unit_conversion import TemperatureConverter

from .const import (
    CONF_MODE_MAP,
    CONF_OVEN_KIND,
    CONF_OVEN_MODE,
    CONF_OVEN_POWER,
    CONF_OVEN_READY,
    CONF_OVEN_SCRIPT,
    CONF_OVEN_SETPOINT,
    CONF_OVEN_START,
    CONF_OVEN_STOP,
    CONF_OVEN_TEMPERATURE,
    DEFAULT_OPTIONS,
    OPT_COMMAND_DELAY,
    OPT_COMMAND_ORDER,
    OPT_READBACK_DELAY,
    OVEN_ENTITIES,
    OVEN_MANUAL,
    OVEN_SCRIPT,
)
from .core.engine import SetOven
from .core.recipe import MAX_OVEN_TEMP, OvenMode

_LOGGER = logging.getLogger(__name__)

# How close the read-back setpoint must be, in the entity's own unit.
SETPOINT_TOLERANCE = 1.0
# Send at most this many times (the first, and one retry).
MAX_ATTEMPTS = 2

# Command orders: the steps for a heating command.
ORDERS: dict[str, tuple[str, ...]] = {
    "mode_temp_power": ("mode", "temp", "power"),
    "power_mode_temp": ("power", "mode", "temp"),
    "temp_mode_power": ("temp", "mode", "power"),
}
DEFAULT_ORDER = "mode_temp_power"

# Control states, shown as an attribute.
STATE_IDLE = "idle"
STATE_SENDING = "sending"
STATE_VERIFYING = "verifying"
STATE_OK = "ok"
STATE_FAILED = "failed"


class CannotControl(Exception):
    """This oven cannot do this command on its own (e.g. no way to turn it off)."""


class OvenError(Exception):
    """A command could not be sent."""


@dataclass(frozen=True)
class Step:
    domain: str
    service: str
    data: dict[str, Any]


@dataclass(frozen=True)
class Expect:
    """What an entity should show once the command has taken effect."""

    entity_id: str
    what: str  # "setpoint", "option" or "power"
    value: Any


@dataclass(frozen=True)
class OvenConfig:
    kind: str = OVEN_MANUAL
    setpoint: str | None = None
    mode: str | None = None
    power: str | None = None
    start: str | None = None
    stop: str | None = None
    temperature: str | None = None
    ready: str | None = None
    script: str | None = None
    # OvenMode value -> option of the mode entity. Grill can never be in here.
    mode_map: Mapping[str, str] = field(default_factory=dict)
    order: str = DEFAULT_ORDER
    command_delay: float = 2.0
    readback_delay: float = 60.0

    @classmethod
    def from_entry(cls, data: Mapping[str, Any], options: Mapping[str, Any]) -> OvenConfig:
        opts = {**DEFAULT_OPTIONS, **options}
        mode_map = {
            k: v for k, v in dict(data.get(CONF_MODE_MAP) or {}).items()
            if k in (OvenMode.CONVENTIONAL.value, OvenMode.FAN.value, OvenMode.OFF.value) and v
        }
        return cls(
            kind=data.get(CONF_OVEN_KIND, OVEN_MANUAL),
            setpoint=data.get(CONF_OVEN_SETPOINT) or None,
            mode=data.get(CONF_OVEN_MODE) or None,
            power=data.get(CONF_OVEN_POWER) or None,
            start=data.get(CONF_OVEN_START) or None,
            stop=data.get(CONF_OVEN_STOP) or None,
            temperature=data.get(CONF_OVEN_TEMPERATURE) or None,
            ready=data.get(CONF_OVEN_READY) or None,
            script=data.get(CONF_OVEN_SCRIPT) or None,
            mode_map=mode_map,
            order=opts[OPT_COMMAND_ORDER] if opts[OPT_COMMAND_ORDER] in ORDERS else DEFAULT_ORDER,
            command_delay=float(opts[OPT_COMMAND_DELAY]),
            readback_delay=float(opts[OPT_READBACK_DELAY]),
        )

    @property
    def controllable(self) -> bool:
        if self.kind == OVEN_SCRIPT:
            return self.script is not None
        return self.kind == OVEN_ENTITIES and self.setpoint is not None


def _domain(entity_id: str) -> str:
    return entity_id.split(".", 1)[0]


def plan_steps(
    cfg: OvenConfig, command: SetOven, was_on: bool, setpoint_value: float | None = None
) -> tuple[list[Step], list[Expect]]:
    """The service calls for ``command``, and what to check afterwards.

    ``setpoint_value`` is the temperature in the setpoint entity's unit (defaults to
    the command's °C). ``was_on`` says whether the oven was heating before; a start
    button is only pressed when it was not. Raises ``CannotControl``.
    """
    if cfg.kind == OVEN_SCRIPT and cfg.script:
        return [
            Step(
                "script",
                "turn_on",
                {
                    "entity_id": cfg.script,
                    "variables": {"temperature": command.temp, "mode": command.mode.value},
                },
            )
        ], []
    if not cfg.controllable or cfg.setpoint is None:
        raise CannotControl("no oven is set up")

    if command.mode == OvenMode.OFF or command.temp is None:
        return _off_steps(cfg)

    if command.temp > MAX_OVEN_TEMP:  # the engine never asks for this; refuse anyway
        raise CannotControl(f"{command.temp:g} °C is above {MAX_OVEN_TEMP:g} °C")

    value = command.temp if setpoint_value is None else setpoint_value
    parts: dict[str, tuple[list[Step], list[Expect]]] = {}

    sp = cfg.setpoint
    match _domain(sp):
        case "number" | "input_number" as domain:
            parts["temp"] = ([Step(domain, "set_value", {"entity_id": sp, "value": value})],
                             [Expect(sp, "setpoint", value)])
        case "climate" | "water_heater" as domain:
            parts["temp"] = ([Step(domain, "set_temperature", {"entity_id": sp, ATTR_TEMPERATURE: value})],
                             [Expect(sp, "setpoint", value)])
        case other:
            raise CannotControl(f"a {other} entity cannot be a setpoint")

    if cfg.mode is not None:
        option = cfg.mode_map.get(command.mode.value)
        if option is None:
            raise CannotControl(f"no oven program is chosen for {command.mode.value}")
        domain = _domain(cfg.mode)
        parts["mode"] = ([Step(domain, "select_option", {"entity_id": cfg.mode, "option": option})],
                         [Expect(cfg.mode, "option", option)])

    if cfg.power is not None:
        domain = _domain(cfg.power)
        parts["power"] = ([Step(domain, "turn_on", {"entity_id": cfg.power})],
                          [Expect(cfg.power, "power", True)])
    elif cfg.start is not None and not was_on:
        parts["power"] = ([Step(_domain(cfg.start), "press", {"entity_id": cfg.start})], [])

    steps: list[Step] = []
    expects: list[Expect] = []
    for name in ORDERS[cfg.order]:
        if name in parts:
            steps += parts[name][0]
            expects += parts[name][1]
    return steps, expects


def _off_steps(cfg: OvenConfig) -> tuple[list[Step], list[Expect]]:
    if cfg.power is not None:
        return ([Step(_domain(cfg.power), "turn_off", {"entity_id": cfg.power})],
                [Expect(cfg.power, "power", False)])
    if cfg.stop is not None:
        return [Step(_domain(cfg.stop), "press", {"entity_id": cfg.stop})], []
    off_option = cfg.mode_map.get(OvenMode.OFF.value)
    if cfg.mode is not None and off_option:
        return ([Step(_domain(cfg.mode), "select_option", {"entity_id": cfg.mode, "option": off_option})],
                [Expect(cfg.mode, "option", off_option)])
    if cfg.setpoint is not None and _domain(cfg.setpoint) in ("climate", "water_heater"):
        domain = _domain(cfg.setpoint)
        return ([Step(domain, "turn_off", {"entity_id": cfg.setpoint})],
                [Expect(cfg.setpoint, "power", False)])
    raise CannotControl("there is no way to turn this oven off")


def read_back(hass: HomeAssistant, expect: Expect) -> str | None:
    """None if the entity shows what was asked, else what is wrong."""
    state = hass.states.get(expect.entity_id)
    if state is None or state.state in ("unavailable", "unknown"):
        return f"{expect.entity_id} is unavailable"
    match expect.what:
        case "setpoint":
            if _domain(expect.entity_id) in ("climate", "water_heater"):
                raw = state.attributes.get(ATTR_TEMPERATURE)
            else:
                raw = state.state
            try:
                value = float(raw)
            except (TypeError, ValueError):
                return f"{expect.entity_id} has no setpoint"
            if abs(value - float(expect.value)) > SETPOINT_TOLERANCE:
                return f"{expect.entity_id} is {value:g}, not {float(expect.value):g}"
        case "option":
            if state.state != expect.value:
                return f"{expect.entity_id} is {state.state}, not {expect.value}"
        case "power":
            on = state.state != "off"
            if on != expect.value:
                return f"{expect.entity_id} is {state.state}"
    return None


# on_result(command, ok, error, manual): manual means this oven cannot do it at all.
ResultCallback = Callable[[SetOven, bool, str | None, bool], None]


class OvenController:
    """Sends one command at a time. A new command replaces one in progress."""

    def __init__(self, hass: HomeAssistant, cfg: OvenConfig, on_result: ResultCallback) -> None:
        self._hass = hass
        self.cfg = cfg
        self._on_result = on_result
        self.state = STATE_IDLE
        self.last_error: str | None = None
        self._command: SetOven | None = None
        self._was_on = False
        self._attempt = 0
        self._expects: list[Expect] = []
        self._task: asyncio.Task[None] | None = None
        self._unsub_readback: CALLBACK_TYPE | None = None

    @callback
    def apply(self, command: SetOven, was_on: bool) -> None:
        self.cancel()
        self._command = command
        self._was_on = was_on
        self._attempt = 0
        self.last_error = None
        self._start_send()

    @callback
    def cancel(self) -> None:
        if self._task is not None and not self._task.done():
            self._task.cancel()
        self._task = None
        if self._unsub_readback is not None:
            self._unsub_readback()
            self._unsub_readback = None
        if self.state in (STATE_SENDING, STATE_VERIFYING):
            self.state = STATE_IDLE

    async def async_turn_off_now(self) -> None:
        """Turn the oven off and wait for it, without read-back or retry.

        For a shutdown, when there is no later to check in or retry: the entry is
        going away, so nothing is reported back either.
        """
        self.cancel()
        command = SetOven(None, OvenMode.OFF)
        try:
            steps, _ = plan_steps(self.cfg, command, was_on=True)
        except CannotControl as err:
            _LOGGER.warning("Could not turn the oven off: %s", err)
            return
        for step in steps:
            try:
                await self._hass.services.async_call(step.domain, step.service, step.data, blocking=True)
            except HomeAssistantError as err:
                _LOGGER.warning("Could not turn the oven off: %s", err)
                return

    @callback
    def _start_send(self) -> None:
        self._task = self._hass.async_create_task(self._send(), "ribbesteker oven command")

    def _setpoint_value(self, command: SetOven) -> float | None:
        """The temperature in the setpoint entity's unit."""
        sp = self.cfg.setpoint
        if command.temp is None or sp is None:
            return None
        if _domain(sp) in ("climate", "water_heater"):
            unit = self._hass.config.units.temperature_unit
        else:
            state = self._hass.states.get(sp)
            unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT) if state else None
        if unit in (UnitOfTemperature.FAHRENHEIT, UnitOfTemperature.KELVIN):
            return round(TemperatureConverter.convert(command.temp, UnitOfTemperature.CELSIUS, unit), 1)
        return command.temp

    async def _send(self) -> None:
        command = self._command
        assert command is not None
        self._attempt += 1
        self.state = STATE_SENDING
        try:
            steps, expects = plan_steps(
                self.cfg, command, self._was_on, self._setpoint_value(command)
            )
        except CannotControl as err:
            self._finish(False, str(err), manual=True)
            return
        try:
            if self.cfg.ready is not None:
                ready = self._hass.states.get(self.cfg.ready)
                if ready is None or ready.state != "on":
                    raise OvenError("the oven does not accept remote commands")
            for index, step in enumerate(steps):
                if index and self.cfg.command_delay > 0:
                    await asyncio.sleep(self.cfg.command_delay)
                await self._hass.services.async_call(step.domain, step.service, step.data, blocking=True)
        except (HomeAssistantError, OvenError) as err:
            _LOGGER.warning("Oven command %s failed (attempt %s): %s", command, self._attempt, err)
            self.last_error = str(err)
            if isinstance(err, OvenError) or self._attempt >= MAX_ATTEMPTS:
                self._finish(False, str(err))
                return
            # Try once more after the read-back delay.
            self.state = STATE_VERIFYING
            self._unsub_readback = async_call_later(self._hass, self.cfg.readback_delay, self._retry)
            return
        if not expects:  # nothing to check (a script, or buttons only)
            self._finish(True, None)
            return
        self._expects = expects
        self.state = STATE_VERIFYING
        self._unsub_readback = async_call_later(self._hass, self.cfg.readback_delay, self._on_readback)

    @callback
    def _retry(self, _now: Any) -> None:
        self._unsub_readback = None
        self._start_send()

    @callback
    def _on_readback(self, _now: Any) -> None:
        self._unsub_readback = None
        if self._command is None:
            return
        problems = [p for p in (read_back(self._hass, e) for e in self._expects) if p]
        if not problems:
            self._finish(True, None)
            return
        self.last_error = "; ".join(problems)
        if self._attempt < MAX_ATTEMPTS:
            _LOGGER.info("The oven did not follow (%s); sending again", self.last_error)
            self._start_send()
            return
        self._finish(False, self.last_error)

    @callback
    def _finish(self, ok: bool, error: str | None, manual: bool = False) -> None:
        command = self._command
        self.state = STATE_OK if ok else STATE_FAILED
        self.last_error = error
        self._task = None
        if command is not None:
            self._on_result(command, ok, error, manual)
