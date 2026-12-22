"""Several probes through Home Assistant."""

from __future__ import annotations

from datetime import timedelta

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
    async_mock_service,
)

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError

from custom_components.ribbesteker.const import (
    CONF_EXTRA_PROBES,
    CONF_NAME,
    CONF_NOTIFY,
    CONF_PERSISTENT,
    CONF_PROBE,
    DEFAULT_OPTIONS,
    DOMAIN,
    EVENT_STEP,
)

from .test_cook import press, status

A, B = "sensor.probe_a", "sensor.probe_b"
CORE = "sensor.ribbe_core_temperature"


def put(hass: HomeAssistant, entity: str, value: float | str) -> None:
    hass.states.async_set(
        entity, str(value), {"unit_of_measurement": "°C", "device_class": "temperature"}
    )


async def run(hass: HomeAssistant, freezer, minutes: int, a=None, b=None) -> None:
    """One minute at a time; ``a`` and ``b`` report each minute, unless None."""
    for _ in range(minutes):
        freezer.tick(timedelta(minutes=1))
        for entity, value in ((A, a), (B, b)):
            if value is not None:
                put(hass, entity, value)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()


@pytest.fixture
async def cook(hass: HomeAssistant):
    phone = async_mock_service(hass, "notify", "mobile_app_phone")
    put(hass, A, 10.0)
    put(hass, B, 12.0)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Ribbe",
        data={
            CONF_NAME: "Ribbe",
            CONF_PROBE: A,
            CONF_EXTRA_PROBES: [B],
            CONF_NOTIFY: ["notify.mobile_app_phone"],
            CONF_PERSISTENT: False,
        },
        options=dict(DEFAULT_OPTIONS),
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await press(hass, "start")
    await press(hass, "oven_set")
    return entry, phone


async def test_the_coldest_probe_is_the_core(hass: HomeAssistant, cook, freezer):
    await run(hass, freezer, 3, a=20.0, b=15.0)
    state = hass.states.get(CORE)
    assert float(state.state) == 15.0
    assert [(p["entity"], p["temperature"], p["used"]) for p in state.attributes["probes"]] == [
        (A, 20.0, False),
        (B, 15.0, True),
    ]
    await run(hass, freezer, 59, a=72.0, b=50.0)
    engine = cook[0].runtime_data.engine
    assert engine.state.phase == "slow"
    assert engine.state.checkpoint_core == 50.0


async def test_one_probe_dropping_out_is_not_a_problem(hass: HomeAssistant, cook, freezer):
    entry, phone = cook
    events = async_capture_events(hass, EVENT_STEP)
    await run(hass, freezer, 10, a=40.0, b=45.0)
    await run(hass, freezer, 8, b=45.0)
    assert status(hass) == "cooking"
    assert entry.runtime_data.engine.tracker.last_reading.temp == 40.0  # no jump to 45
    told = [c.data for c in phone if c.data["data"]["tag"] == "ribbesteker_probe_sensor_probe_a"]
    assert len(told) == 1
    assert "has stopped reporting" in told[0]["message"]
    assert [e.data["reason"] for e in events if e.data["type"] == "probe_set_aside"] == ["no_reading"]

    await run(hass, freezer, 1, a=44.0, b=46.0)
    assert entry.runtime_data.engine.tracker.last_reading.temp == 44.0
    assert phone[-1].data["message"] == "clear_notification"


async def test_all_probes_silent_is_a_problem(hass: HomeAssistant, cook, freezer):
    await run(hass, freezer, 3, a=20.0, b=15.0)
    await run(hass, freezer, 8)
    assert status(hass) == "problem"
    assert hass.states.get("sensor.ribbe_status").attributes["alerts"] == ["probe_stale"]


async def test_a_lost_coldest_probe_survives_a_reload(hass: HomeAssistant, cook, freezer):
    entry, _ = cook
    await run(hass, freezer, 10, a=40.0, b=45.0)
    await run(hass, freezer, 7, b=45.0)
    hass.states.async_set(A, "unavailable")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await run(hass, freezer, 1, b=45.0)
    assert entry.runtime_data.engine.tracker.last_reading.temp == 40.0


async def test_single_probe_lists_no_probes(hass: HomeAssistant, loaded):
    assert hass.states.get(CORE).attributes["probes"] == []
    assert float(hass.states.get(CORE).state) == 10.0


async def test_setup_with_more_probes(hass: HomeAssistant):
    put(hass, A, 10.0)
    put(hass, B, 12.0)
    flow = hass.config_entries.flow
    result = await flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    first = {"name": "Ribbe", "probe_entity": A, "extra_probes": [A, B]}
    # Several probes cannot be entered by hand.
    result = await flow.async_configure(result["flow_id"], {**first, "probe_manual": True})
    assert result["errors"] == {"extra_probes": "manual_single"}
    result = await flow.async_configure(result["flow_id"], {**first, "probe_manual": False})
    assert result["step_id"] == "oven"
    result = await flow.async_configure(result["flow_id"], {"oven_kind": "manual"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert entry.runtime_data.probe_entities == [A, B]  # the main one only once

    # Cleared in the reconfiguration: back to one probe.
    result = await flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
    )
    result = await flow.async_configure(result["flow_id"], {"probe_entity": A})
    result = await flow.async_configure(result["flow_id"], {"oven_kind": "manual"})
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.runtime_data.probe_entities == [A]


async def trust(hass: HomeAssistant, probe: str, trusted: bool) -> None:
    await hass.services.async_call(
        DOMAIN, "set_probe_trusted", {"probe": probe, "trusted": trusted}, blocking=True
    )
    await hass.async_block_till_done()


async def test_the_user_sets_a_frozen_probe_aside(hass: HomeAssistant, cook, freezer):
    entry, phone = cook
    events = async_capture_events(hass, EVENT_STEP)
    await run(hass, freezer, 5, a=40.0, b=48.0)
    told = len(phone)
    await trust(hass, A, False)
    tracker = entry.runtime_data.engine.tracker
    assert tracker.last_reading.temp == 48.0  # at once, not at the next reading
    await run(hass, freezer, 2, a=40.0, b=49.0)
    state = hass.states.get(CORE)
    assert float(state.state) == 49.0
    assert [p["status"] for p in state.attributes["probes"]] == ["ignored", "ok"]
    assert len(phone) == told  # the user did it: nothing to tell
    assert [e.data["reason"] for e in events if e.data["type"] == "probe_set_aside"] == ["ignored"]

    # Kept through a reload, and until the user says otherwise.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await run(hass, freezer, 1, a=40.0, b=50.0)
    assert entry.runtime_data.engine.tracker.last_reading.temp == 50.0
    await trust(hass, A, True)
    assert entry.runtime_data.engine.tracker.last_reading.temp == 40.0
    assert [e.data["probe"] for e in events if e.data["type"] == "probe_back"] == [A]


async def test_ignoring_a_probe_clears_its_notification(hass: HomeAssistant, cook, freezer):
    _, phone = cook
    events = async_capture_events(hass, EVENT_STEP)
    await run(hass, freezer, 10, a=40.0, b=45.0)
    await run(hass, freezer, 8, b=45.0)
    await trust(hass, A, False)
    assert phone[-1].data["message"] == "clear_notification"
    assert not [e for e in events if e.data["type"] == "probe_back"]


async def test_what_cannot_be_ignored(hass: HomeAssistant, cook):
    with pytest.raises(ServiceValidationError):
        await trust(hass, "sensor.other", False)
    await trust(hass, A, False)
    with pytest.raises(ServiceValidationError, match="At least one"):
        await trust(hass, B, False)


async def test_a_single_probe_cannot_be_ignored(hass: HomeAssistant, loaded):
    probe = hass.config_entries.async_entries(DOMAIN)[0].data[CONF_PROBE]
    with pytest.raises(ServiceValidationError, match="only one"):
        await trust(hass, probe, False)
