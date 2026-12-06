"""A cook through Home Assistant: entities, the manual oven, probe, timers, restart."""

from __future__ import annotations

from datetime import timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import async_capture_events, async_fire_time_changed

from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util

from custom_components.ribbesteker.const import DOMAIN, EVENT_STEP
from custom_components.ribbesteker.coordinator import probe_celsius

from .conftest import PROBE, set_probe

STATUS = "sensor.ribbe_status"


async def press(hass: HomeAssistant, key: str) -> None:
    await hass.services.async_call("button", "press", {"entity_id": f"button.ribbe_{key}"}, blocking=True)
    await hass.async_block_till_done()


async def advance(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    minutes: float,
    probe: float | None = None,
    every: float = 1.0,
) -> None:
    """Move the clock in steps. With ``probe`` the probe reports at every step."""
    left = minutes
    while left > 0:
        step = min(every, left)
        freezer.tick(timedelta(minutes=step))
        left -= step
        if probe is not None:
            set_probe(hass, probe)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    # Let the throttled entity update run.
    freezer.tick(timedelta(seconds=11))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


def status(hass: HomeAssistant) -> str:
    return hass.states.get(STATUS).state


async def test_entities_when_idle(hass: HomeAssistant, loaded):
    assert status(hass) == "idle"
    assert hass.states.get("select.ribbe_recipe").state == "Langtidsstekt ribbe (NRK)"
    assert hass.states.get("select.ribbe_estimate").state == "Normal (5–7 cm)"
    assert hass.states.get("datetime.ribbe_start_time").state == "unknown"
    assert hass.states.get("binary_sensor.ribbe_action_required").state == "off"
    assert hass.states.get("binary_sensor.ribbe_off_track").state == "off"
    for key in ("start", "done", "oven_set", "skip_step", "abort", "reset"):
        assert hass.states.get(f"button.ribbe_{key}") is not None
    for key in (
        "phase",
        "target_oven_temperature",
        "expected_core_temperature",
        "core_rate",
        "next_step",
        "next_step_at",
        "predicted_finish",
    ):
        assert hass.states.get(f"sensor.ribbe_{key}") is not None


async def test_cook_with_a_manual_oven(hass: HomeAssistant, loaded, freezer):
    events = async_capture_events(hass, EVENT_STEP)
    await press(hass, "start")

    # The rib is in now; the oven is set by hand.
    assert status(hass) == "attention"
    state = hass.states.get(STATUS)
    assert state.attributes["oven_change"] is True
    assert "170 °C, top and bottom heat" in state.attributes["action"]
    assert hass.states.get("sensor.ribbe_target_oven_temperature").state == "170.0"
    assert hass.states.get("sensor.ribbe_phase").attributes["phase"] == "render"
    assert any(e.data["type"] == "set_oven" and e.data["temp"] == 170 for e in events)
    assert hass.states.get("persistent_notification.ribbesteker_oven") is None  # not an entity
    notifications = hass.data["persistent_notification"]
    assert "ribbesteker_oven" in notifications

    await press(hass, "oven_set")
    assert status(hass) == "cooking"
    assert "ribbesteker_oven" not in notifications

    # An hour at 170 °C, core 70 °C at the checkpoint: 4 h at 90 °C.
    await advance(hass, freezer, 60, probe=70.0)
    phase = hass.states.get("sensor.ribbe_phase")
    assert phase.attributes["phase"] == "slow"
    assert phase.attributes["durations"]["slow"] == 240
    assert any(e.data["type"] == "checkpoint" for e in events)
    assert status(hass) == "attention"
    assert hass.states.get("sensor.ribbe_target_oven_temperature").state == "90.0"
    assert hass.states.get("binary_sensor.ribbe_action_required").state == "on"

    # Done clears the oven change first, then confirms the flip.
    await press(hass, "done")
    assert loaded.runtime_data.oven_pending is None
    assert status(hass) == "attention"
    await press(hass, "done")
    assert status(hass) == "cooking"
    assert hass.states.get("binary_sensor.ribbe_action_required").state == "off"


async def test_probe_stale_is_a_problem_and_a_rereported_value_is_fresh(
    hass: HomeAssistant, loaded, freezer
):
    await press(hass, "start")
    await press(hass, "oven_set")
    # The probe writes the same value again every minute: that keeps it fresh.
    await advance(hass, freezer, 10, probe=10.0)
    assert status(hass) == "cooking"
    # Then it goes quiet.
    await advance(hass, freezer, 6)
    assert status(hass) == "problem"
    assert hass.states.get("binary_sensor.ribbe_off_track").state == "on"
    assert hass.states.get(STATUS).attributes["alerts"] == ["probe_stale"]
    await advance(hass, freezer, 1, probe=20.0)
    assert status(hass) == "cooking"


async def test_stale_probe_does_not_wake_the_coordinator_at_once(
    hass: HomeAssistant, loaded, freezer
):
    # A wakeup in the past fires at once, schedules the next one at once, and so on.
    await press(hass, "start")
    await press(hass, "oven_set")
    await advance(hass, freezer, 6)
    assert status(hass) == "problem"
    coordinator = loaded.runtime_data
    ticks = []
    real_tick = coordinator.engine.tick
    coordinator.engine.tick = lambda now: ticks.append(now) or real_tick(now)
    for _ in range(3):
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert coordinator._wakeup_at > dt_util.utcnow()
    assert ticks == []


async def test_unavailable_probe_counts_as_no_reading(hass: HomeAssistant, loaded, freezer):
    await press(hass, "start")
    await press(hass, "oven_set")
    await advance(hass, freezer, 2, probe=12.0)
    hass.states.async_set(PROBE, "unavailable")
    await advance(hass, freezer, 6)
    assert status(hass) == "problem"


async def test_restart_resumes_the_cook(hass: HomeAssistant, loaded, freezer):
    await press(hass, "start")
    await press(hass, "oven_set")
    await advance(hass, freezer, 30, probe=40.0)
    assert await hass.config_entries.async_unload(loaded.entry_id)
    await hass.async_block_till_done()

    # HA is down for 40 minutes; the checkpoint at 60 min passes meanwhile.
    freezer.tick(timedelta(minutes=40))
    set_probe(hass, 70.0)
    assert await hass.config_entries.async_setup(loaded.entry_id)
    await hass.async_block_till_done()

    coordinator = loaded.runtime_data
    assert coordinator.engine.state.phase == "slow"
    # The oven change for the slow stage is asked for once.
    assert coordinator.oven_pending is not None and coordinator.oven_pending.temp == 90
    assert status(hass) == "attention"


async def test_scheduled_start_and_locked_selects(hass: HomeAssistant, loaded, freezer):
    start = dt_util.utcnow() + timedelta(hours=3)
    await hass.services.async_call(
        "select", "select_option",
        {"entity_id": "select.ribbe_estimate", "option": "Tykk (8–9 cm)"}, blocking=True,
    )
    await hass.services.async_call(
        "datetime", "set_value",
        {"entity_id": "datetime.ribbe_start_time", "datetime": start}, blocking=True,
    )
    await press(hass, "start")
    assert status(hass) == "scheduled"
    assert hass.states.get("select.ribbe_estimate").state == "Tykk (8–9 cm)"
    assert dt_util.parse_datetime(hass.states.get("datetime.ribbe_start_time").state) == start.replace(microsecond=0)

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "select", "select_option",
            {"entity_id": "select.ribbe_estimate", "option": "Tynn (2–4 cm)"}, blocking=True,
        )

    # Tempering begins an hour before the start: an informational action.
    await advance(hass, freezer, 121)
    assert loaded.runtime_data.engine.state.phase == "tempering"
    assert status(hass) == "attention"


async def test_services_extend_abort_and_reset(hass: HomeAssistant, loaded, freezer):
    await hass.services.async_call(DOMAIN, "start", {}, blocking=True)
    await hass.services.async_call(DOMAIN, "oven_set", {}, blocking=True)
    coordinator = loaded.runtime_data
    ends = coordinator.engine.state.phase_ends_at
    await hass.services.async_call(DOMAIN, "extend_phase", {"minutes": 15}, blocking=True)
    assert coordinator.engine.state.phase_ends_at == ends + timedelta(minutes=15)

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "start", {}, blocking=True)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "reset", {}, blocking=True)

    await hass.services.async_call(DOMAIN, "abort", {}, blocking=True)
    await hass.async_block_till_done()
    assert status(hass) == "aborted"
    # The oven was on: the user is asked to turn it off.
    assert coordinator.oven_pending is not None and coordinator.oven_pending.temp is None

    await hass.services.async_call(DOMAIN, "reset", {}, blocking=True)
    await hass.async_block_till_done()
    assert status(hass) == "idle"
    assert coordinator.oven_pending is None


async def test_start_service_with_recipe_and_estimate(hass: HomeAssistant, loaded):
    await hass.services.async_call(
        DOMAIN, "start",
        {"recipe": "nrk_langtidsstekt_ribbe", "estimate": "thin"}, blocking=True,
    )
    await hass.async_block_till_done()
    assert loaded.runtime_data.engine.state.estimate == "thin"
    await hass.services.async_call(DOMAIN, "abort", {}, blocking=True)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "start", {"recipe": "nope"}, blocking=True)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "start", {"estimate": "huge"}, blocking=True)


async def test_fast_probe_does_not_flood_the_state_machine(hass: HomeAssistant, loaded, freezer):
    await press(hass, "start")
    await press(hass, "oven_set")
    updates = []
    loaded.runtime_data.async_add_listener(lambda: updates.append(1))
    # One reading a second for two minutes, rising steadily.
    for i in range(120):
        freezer.tick(timedelta(seconds=1))
        set_probe(hass, 20 + i * 0.05)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    # Throttled to one update per 10 s, not one per reading.
    assert len(updates) <= 14


def test_probe_in_fahrenheit_is_converted():
    state = State(PROBE, "158", {"unit_of_measurement": "°F"})
    assert probe_celsius(state) == pytest.approx(70.0)
    assert probe_celsius(State(PROBE, "unavailable")) is None
    assert probe_celsius(State(PROBE, "n/a")) is None
    assert probe_celsius(None) is None


async def test_extend_refused_at_a_phase_end_still_sends_the_next_step(
    hass: HomeAssistant, loaded, freezer
):
    """+5 min pressed as the 210 °C stage ends, before its timer has fired."""
    await press(hass, "start")
    await press(hass, "oven_set")
    coordinator = loaded.runtime_data
    for _ in range(4):  # render, slow, stage3, stage4
        await hass.services.async_call(DOMAIN, "skip_phase", {}, blocking=True)
    await hass.async_block_till_done()
    assert coordinator.engine.state.phase == "stage5"
    await press(hass, "oven_set")
    events = async_capture_events(hass, EVENT_STEP)
    freezer.tick(timedelta(minutes=14))
    set_probe(hass, 95.0)  # keeps the probe fresh
    await hass.async_block_till_done()
    freezer.tick(timedelta(minutes=1, seconds=2))  # past the end; the timer has not run yet
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "extend_phase", {"minutes": 5}, blocking=True)
    await hass.async_block_till_done()
    assert coordinator.engine.state.phase == "grill"
    assert [e.data["phase"] for e in events if e.data["type"] == "action_required"] == ["grill"]
    assert status(hass) == "attention"
    assert hass.states.get(STATUS).attributes["urgent"] is True
