"""Oven control (M4): the step planner, and a cook against a fake oven of helpers."""

from __future__ import annotations

from datetime import timedelta

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
    async_mock_service,
)

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from custom_components.ribbesteker.const import (
    CONF_MODE_MAP,
    CONF_NAME,
    CONF_NOTIFY,
    CONF_OVEN_KIND,
    CONF_OVEN_MODE,
    CONF_OVEN_POWER,
    CONF_OVEN_READY,
    CONF_OVEN_SCRIPT,
    CONF_OVEN_SETPOINT,
    CONF_OVEN_START,
    CONF_OVEN_STOP,
    CONF_PERSISTENT,
    CONF_PROBE,
    DEFAULT_OPTIONS,
    DOMAIN,
    EVENT_STEP,
    OPT_COMMAND_DELAY,
    OVEN_ENTITIES,
    OVEN_SCRIPT,
)
from custom_components.ribbesteker.core.engine import SetOven
from custom_components.ribbesteker.core.recipe import OvenMode
from custom_components.ribbesteker.oven import CannotControl, OvenConfig, plan_steps

from .conftest import PROBE, set_probe
from .test_cook import advance, press, status

SETPOINT = "input_number.oven_setpoint"
PROGRAM = "input_select.oven_program"
POWER = "input_boolean.oven_power"
MODE_MAP = {"conventional": "Top and bottom", "fan": "True fan", "off": "Off"}

HEAT_170 = SetOven(170.0, OvenMode.CONVENTIONAL)
FAN_90 = SetOven(90.0, OvenMode.FAN)
OFF = SetOven(None, OvenMode.OFF)


# ----- the step planner ------------------------------------------------------------


def cfg(**kwargs) -> OvenConfig:
    base = dict(kind=OVEN_ENTITIES, setpoint="number.sp", mode="select.prog", power="switch.p",
                mode_map=MODE_MAP)
    base.update(kwargs)
    return OvenConfig(**base)


def calls(steps):
    return [(s.domain, s.service) for s in steps]


def test_default_order_is_program_temperature_start():
    steps, expects = plan_steps(cfg(), HEAT_170, was_on=False)
    assert calls(steps) == [("select", "select_option"), ("number", "set_value"), ("switch", "turn_on")]
    assert steps[0].data["option"] == "Top and bottom"
    assert steps[1].data["value"] == 170.0
    assert [(e.what, e.value) for e in expects] == [("option", "Top and bottom"), ("setpoint", 170.0), ("power", True)]


def test_other_orders():
    steps, _ = plan_steps(cfg(order="power_mode_temp"), FAN_90, was_on=True)
    assert calls(steps) == [("switch", "turn_on"), ("select", "select_option"), ("number", "set_value")]
    steps, _ = plan_steps(cfg(order="temp_mode_power"), FAN_90, was_on=True)
    assert calls(steps)[0] == ("number", "set_value")


def test_start_button_only_when_the_oven_was_off():
    c = cfg(power=None, start="button.start", stop="button.stop")
    steps, _ = plan_steps(c, HEAT_170, was_on=False)
    assert ("button", "press") in calls(steps)
    steps, _ = plan_steps(c, FAN_90, was_on=True)
    assert ("button", "press") not in calls(steps)
    steps, _ = plan_steps(c, OFF, was_on=True)
    assert steps[0].data == {"entity_id": "button.stop"}


def test_ways_to_turn_off():
    assert calls(plan_steps(cfg(), OFF, True)[0]) == [("switch", "turn_off")]
    steps, expects = plan_steps(cfg(power=None), OFF, True)
    assert steps[0].data["option"] == "Off" and expects[0].value == "Off"
    steps, _ = plan_steps(cfg(power=None, mode=None, setpoint="climate.oven"), OFF, True)
    assert calls(steps) == [("climate", "turn_off")]
    with pytest.raises(CannotControl):
        plan_steps(cfg(power=None, mode_map={"conventional": "A", "fan": "B"}), OFF, True)


def test_climate_setpoint_and_safety():
    steps, expects = plan_steps(cfg(setpoint="climate.oven", mode=None, power=None), FAN_90, True)
    assert steps[0].data == {"entity_id": "climate.oven", "temperature": 90.0}
    with pytest.raises(CannotControl):
        plan_steps(cfg(), SetOven(250.0, OvenMode.FAN), True)
    with pytest.raises(CannotControl):  # no program chosen for fan
        plan_steps(cfg(mode_map={"conventional": "A"}), FAN_90, True)


def test_script_gets_temperature_and_mode():
    c = OvenConfig(kind=OVEN_SCRIPT, script="script.oven")
    steps, expects = plan_steps(c, FAN_90, True)
    assert steps[0].data == {"entity_id": "script.oven", "variables": {"temperature": 90.0, "mode": "fan"}}
    assert expects == []
    steps, _ = plan_steps(c, OFF, True)
    assert steps[0].data["variables"] == {"temperature": None, "mode": "off"}


# ----- against a fake oven ----------------------------------------------------------


async def fake_oven(hass: HomeAssistant) -> None:
    assert await async_setup_component(
        hass, "input_number",
        {"input_number": {"oven_setpoint": {"min": 0, "max": 250, "step": 5, "unit_of_measurement": "°C"}}},
    )
    assert await async_setup_component(
        hass, "input_select",
        {"input_select": {"oven_program": {"options": ["Top and bottom", "True fan", "Grill", "Off"]}}},
    )
    assert await async_setup_component(hass, "input_boolean", {"input_boolean": {"oven_power": {}}})
    await hass.async_block_till_done()


def oven_entry(**data) -> MockConfigEntry:
    base = {
        CONF_NAME: "Ribbe",
        CONF_PROBE: PROBE,
        CONF_NOTIFY: [],
        CONF_PERSISTENT: True,
        CONF_OVEN_KIND: OVEN_ENTITIES,
        CONF_OVEN_SETPOINT: SETPOINT,
        CONF_OVEN_MODE: PROGRAM,
        CONF_OVEN_POWER: POWER,
        CONF_MODE_MAP: MODE_MAP,
    }
    base.update(data)
    return MockConfigEntry(
        domain=DOMAIN, title="Ribbe", data=base,
        options={**DEFAULT_OPTIONS, OPT_COMMAND_DELAY: 0},
    )


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> MockConfigEntry:
    set_probe(hass, 10.0)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def oven(hass: HomeAssistant) -> tuple[float, str, str]:
    return (
        float(hass.states.get(SETPOINT).state),
        hass.states.get(PROGRAM).state,
        hass.states.get(POWER).state,
    )


async def test_oven_follows_the_cook(hass: HomeAssistant, freezer):
    await fake_oven(hass)
    entry = await setup(hass, oven_entry())
    events = async_capture_events(hass, EVENT_STEP)
    assert hass.states.get("switch.ribbe_oven_control").state == "on"

    await press(hass, "start")
    assert oven(hass) == (170.0, "Top and bottom", "on")
    # No instruction for the user: the oven is being set.
    assert status(hass) == "cooking"
    assert entry.runtime_data.oven_pending is None
    assert hass.states.get("sensor.ribbe_target_oven_temperature").attributes["control"] == "verifying"

    await advance(hass, freezer, 1.1)
    assert hass.states.get("sensor.ribbe_target_oven_temperature").attributes["control"] == "ok"
    assert any(e.data["type"] == "oven_set" for e in events)

    # The checkpoint, then the slow stage at 90 °C with the fan.
    await advance(hass, freezer, 60, probe=70.0)
    assert oven(hass) == (90.0, "True fan", "on")
    # Only the flip is left for the user.
    assert status(hass) == "attention"
    assert "oven" not in (hass.states.get("sensor.ribbe_status").attributes["action"] or "").lower()

    await hass.services.async_call(DOMAIN, "abort", {}, blocking=True)
    await hass.async_block_till_done()
    assert oven(hass)[2] == "off"
    assert status(hass) == "aborted"


async def test_oven_that_does_not_follow_becomes_manual(hass: HomeAssistant, freezer):
    # A setpoint whose integration accepts the call but never changes.
    hass.states.async_set("number.stuck", "20", {"unit_of_measurement": "°C"})
    set_value = async_mock_service(hass, "number", "set_value")
    await fake_oven(hass)
    entry = await setup(hass, oven_entry(**{CONF_OVEN_SETPOINT: "number.stuck"}))
    events = async_capture_events(hass, EVENT_STEP)

    await press(hass, "start")
    assert len(set_value) == 1
    await advance(hass, freezer, 1.1)
    assert len(set_value) == 2  # sent once more
    assert status(hass) == "cooking"
    await advance(hass, freezer, 1.1)

    assert status(hass) == "problem"
    attrs = hass.states.get("sensor.ribbe_status").attributes
    assert "oven_not_following" in attrs["alerts"]
    assert "170 °C" in attrs["action"]
    assert hass.states.get("binary_sensor.ribbe_off_track").state == "on"
    assert any(e.data["type"] == "oven_failed" for e in events)
    assert "ribbesteker_oven" in hass.data["persistent_notification"]

    await press(hass, "oven_set")
    assert status(hass) == "cooking"
    assert entry.runtime_data.oven_verified


async def test_remote_control_off_means_manual(hass: HomeAssistant, freezer):
    await fake_oven(hass)
    hass.states.async_set("binary_sensor.remote", "off")
    await setup(hass, oven_entry(**{CONF_OVEN_READY: "binary_sensor.remote"}))
    await press(hass, "start")
    assert oven(hass)[0] == 0.0  # nothing was sent
    assert status(hass) == "problem"
    assert "remote" in hass.states.get("sensor.ribbe_target_oven_temperature").attributes["last_error"]


async def test_control_switch_hands_the_oven_to_the_user(hass: HomeAssistant, freezer):
    await fake_oven(hass)
    entry = await setup(hass, oven_entry())
    await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.ribbe_oven_control"}, blocking=True)
    await press(hass, "start")
    assert oven(hass)[2] == "off"  # untouched
    assert status(hass) == "attention"
    assert entry.runtime_data.oven_pending == HEAT_170

    # Back on mid-cook: the current setting is sent, and the instruction goes away.
    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.ribbe_oven_control"}, blocking=True)
    await hass.async_block_till_done()
    assert oven(hass) == (170.0, "Top and bottom", "on")
    assert entry.runtime_data.oven_pending is None
    assert status(hass) == "cooking"


async def test_restart_while_checking_sends_again(hass: HomeAssistant, freezer):
    await fake_oven(hass)
    entry = await setup(hass, oven_entry())
    await press(hass, "start")
    assert not entry.runtime_data.oven_verified
    assert await hass.config_entries.async_unload(entry.entry_id)
    # Someone turns the oven off while HA is down.
    await hass.services.async_call("input_boolean", "turn_off", {"entity_id": POWER}, blocking=True)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert oven(hass) == (170.0, "Top and bottom", "on")
    await advance(hass, freezer, 1.1)
    assert entry.runtime_data.oven_verified


async def test_verified_command_is_not_sent_again_after_restart(hass: HomeAssistant, freezer):
    await fake_oven(hass)
    entry = await setup(hass, oven_entry())
    await press(hass, "start")
    await advance(hass, freezer, 1.1)
    assert await hass.config_entries.async_unload(entry.entry_id)
    calls_ = async_mock_service(hass, "input_number", "set_value")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert calls_ == []


async def test_script_oven(hass: HomeAssistant, freezer):
    script_calls = async_mock_service(hass, "script", "turn_on")
    entry = await setup(
        hass,
        oven_entry(**{CONF_OVEN_KIND: OVEN_SCRIPT, CONF_OVEN_SCRIPT: "script.oven",
                      CONF_OVEN_SETPOINT: None, CONF_OVEN_MODE: None, CONF_OVEN_POWER: None}),
    )
    await press(hass, "start")
    assert script_calls[-1].data["variables"] == {"temperature": 170.0, "mode": "conventional"}
    assert entry.runtime_data.oven_verified
    assert status(hass) == "cooking"


async def test_no_switch_without_an_oven(hass: HomeAssistant, loaded):
    assert hass.states.get("switch.ribbe_oven_control") is None


async def test_buttons_oven_without_off_is_manual_for_off(hass: HomeAssistant, freezer):
    """An oven with a start button but no way to turn it off asks the user to."""
    await fake_oven(hass)
    assert await async_setup_component(hass, "input_button", {"input_button": {"oven_start": {}}})
    entry = await setup(
        hass,
        oven_entry(**{CONF_OVEN_POWER: None, CONF_OVEN_START: "input_button.oven_start",
                      CONF_OVEN_STOP: None, CONF_MODE_MAP: {"conventional": "Top and bottom", "fan": "True fan"}}),
    )
    await press(hass, "start")
    await hass.services.async_call(DOMAIN, "abort", {}, blocking=True)
    await hass.async_block_till_done()
    assert entry.runtime_data.oven_pending == OFF
    assert "ribbesteker_oven" in hass.data["persistent_notification"]
