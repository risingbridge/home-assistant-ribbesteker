"""The dry run (M6): a whole cook at high speed with a simulated probe."""

from __future__ import annotations

from datetime import timedelta

import pytest
from pytest_homeassistant_custom_component.common import async_capture_events, async_fire_time_changed

from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

from custom_components.ribbesteker.const import DOMAIN, EVENT_STEP

from .conftest import set_probe
from .test_oven import POWER, SETPOINT, fake_oven, oven, oven_entry, setup

STATUS = "sensor.ribbe_status"


async def run_for(hass: HomeAssistant, freezer, seconds: int) -> None:
    for _ in range(seconds):
        freezer.tick(timedelta(seconds=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=11))  # the throttled entity update
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def dry_run(hass: HomeAssistant, **data) -> None:
    await hass.services.async_call(DOMAIN, "dry_run", data, blocking=True)
    await hass.async_block_till_done()


async def test_dry_run_cooks_and_leaves_no_trace(hass: HomeAssistant, loaded, freezer):
    coordinator = loaded.runtime_data
    events = async_capture_events(hass, EVENT_STEP)
    before = coordinator._stored_data()

    # 120×: 7 h of cooking in 3.5 min. Done by itself.
    await dry_run(hass, speed=120, auto_confirm=True)
    state = hass.states.get(STATUS)
    assert state.attributes["dry_run"] is True
    assert state.state == "attention"  # the oven change, for a manual oven
    # The real probe is not used.
    set_probe(hass, 95.0)
    await hass.async_block_till_done()
    assert coordinator.engine.tracker.latest(coordinator.now()) < 20

    await run_for(hass, freezer, 7 * 30 + 30)
    assert hass.states.get(STATUS).state == "done"
    kinds = [e.data["type"] for e in events]
    assert "checkpoint" in kinds and kinds[-1] == "finished"
    assert all(e.data.get("dry_run") for e in events)
    # The chart history follows the dry run's clock: a point a tick (2 cook minutes).
    assert len(coordinator.history) > 200
    # Nothing of the dry run was saved.
    assert coordinator._stored_data() == before
    # The real notifications are marked.
    titles = [n["title"] for n in hass.data["persistent_notification"].values()]
    assert titles and all(t.startswith("Dry run: ") for t in titles)

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "start", {}, blocking=True)

    # Reset ends it: back to the state from before, and the real probe again.
    await hass.services.async_call(DOMAIN, "reset", {}, blocking=True)
    await hass.async_block_till_done()
    assert coordinator.dry_run is None
    assert hass.states.get(STATUS).state == "idle"
    assert hass.states.get(STATUS).attributes["dry_run"] is False
    after = coordinator._stored_data()
    # The same cook state; the probe has a new, real reading.
    assert after["engine"]["state"] == before["engine"]["state"]
    assert {k: v for k, v in after.items() if k != "engine"} == {
        k: v for k, v in before.items() if k != "engine"
    }
    assert after["engine"]["probe"]["readings"][-1][1] == 95.0
    assert not hass.data["persistent_notification"]


async def test_dry_run_waits_for_the_user(hass: HomeAssistant, loaded, freezer):
    await dry_run(hass, speed=60)
    await hass.services.async_call(DOMAIN, "oven_set", {}, blocking=True)
    # The rib is in, render runs an hour: one minute at 60×.
    await run_for(hass, freezer, 65)
    state = hass.states.get(STATUS)
    assert state.state == "attention"
    assert state.attributes["phase"] == "slow"
    # It waits: the action is still there 10 cook minutes later.
    await run_for(hass, freezer, 10)
    assert hass.states.get(STATUS).attributes["phase"] == "slow"

    await hass.services.async_call(DOMAIN, "stop_dry_run", {}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(STATUS).state == "idle"


async def test_dry_run_with_a_start_time_and_the_fake_oven(hass: HomeAssistant, freezer):
    await fake_oven(hass)
    entry = await setup(hass, oven_entry())
    with pytest.raises(Exception, match="speed"):  # the schema: out of range
        await dry_run(hass, speed=0)
    await dry_run(hass, speed=60, start_in=90, auto_confirm=True, use_oven=True)
    assert hass.states.get(STATUS).attributes["phase"] in ("planned", "tempering")
    # Tempering and preheating before the start; the preheat drives the fake oven.
    await run_for(hass, freezer, 80)
    assert oven(hass)[0] == 170.0
    assert entry.runtime_data.engine.state.start_time is not None

    # Stopping mid-cook turns the oven off again.
    await hass.services.async_call(DOMAIN, "stop_dry_run", {}, blocking=True)
    await hass.async_block_till_done()
    await run_for(hass, freezer, 5)
    assert oven(hass)[2] == "off"
    assert hass.states.get(SETPOINT) is not None


async def test_dry_run_needs_an_oven_to_drive_one(hass: HomeAssistant, loaded):
    with pytest.raises(ServiceValidationError):
        await dry_run(hass, use_oven=True)
    assert loaded.runtime_data.dry_run is None


async def test_reload_during_a_dry_run_turns_the_oven_off(hass: HomeAssistant, freezer):
    # Nothing of the dry run is saved: after the reload nobody would know the oven is on.
    await fake_oven(hass)
    entry = await setup(hass, oven_entry())
    await dry_run(hass, speed=60, use_oven=True)
    await run_for(hass, freezer, 5)
    assert oven(hass)[2] == "on"
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert oven(hass)[2] == "off"
    assert entry.runtime_data.dry_run is None
    assert hass.states.get(STATUS).state == "idle"


async def test_ha_stop_during_a_dry_run_turns_the_oven_off(hass: HomeAssistant, freezer):
    # Home Assistant does not unload config entries when it stops.
    await fake_oven(hass)
    await setup(hass, oven_entry())
    await dry_run(hass, speed=60, use_oven=True)
    await run_for(hass, freezer, 5)
    assert oven(hass)[2] == "on"
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()
    assert oven(hass)[2] == "off"


async def test_reload_after_a_dry_run_without_the_oven_leaves_it_alone(hass: HomeAssistant, freezer):
    await fake_oven(hass)
    entry = await setup(hass, oven_entry())
    await hass.services.async_call("input_boolean", "turn_on", {"entity_id": POWER}, blocking=True)
    await dry_run(hass, speed=60)
    await run_for(hass, freezer, 5)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert oven(hass)[2] == "on"
