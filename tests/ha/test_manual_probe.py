"""A manual probe through Home Assistant: an input_number helper set by hand."""

from __future__ import annotations

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.setup import async_setup_component

from custom_components.ribbesteker.const import (
    CONF_NAME,
    CONF_NOTIFY,
    CONF_PERSISTENT,
    CONF_PROBE,
    CONF_PROBE_MANUAL,
    DEFAULT_OPTIONS,
    DOMAIN,
)

from .test_cook import advance, press, status

HELPER = "input_number.core"
ACTION_REQUIRED = "binary_sensor.ribbe_action_required"


async def setup_manual(hass: HomeAssistant) -> tuple[MockConfigEntry, list]:
    phone = async_mock_service(hass, "notify", "mobile_app_phone")
    assert await async_setup_component(
        hass,
        "input_number",
        {"input_number": {"core": {"min": 0, "max": 110, "step": 0.1, "initial": 10, "unit_of_measurement": "°C"}}},
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Ribbe",
        data={
            CONF_NAME: "Ribbe",
            CONF_PROBE: HELPER,
            CONF_PROBE_MANUAL: True,
            CONF_NOTIFY: ["notify.mobile_app_phone"],
            CONF_PERSISTENT: False,
        },
        options=dict(DEFAULT_OPTIONS),
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry, phone


async def record(hass: HomeAssistant, temperature: float) -> None:
    await hass.services.async_call(
        DOMAIN, "record_core_temperature", {"temperature": temperature}, blocking=True
    )
    await hass.async_block_till_done()


def sent(phone: list) -> list[dict]:
    return [c.data for c in phone if c.data["message"] != "clear_notification"]


async def test_a_cook_with_readings_entered_by_hand(hass: HomeAssistant, freezer):
    entry, phone = await setup_manual(hass)
    coordinator = entry.runtime_data
    assert coordinator.settings.probe_manual
    await press(hass, "start")
    await press(hass, "oven_set")

    # Half an hour without a reading is not a problem with a manual probe.
    await advance(hass, freezer, 40)
    assert status(hass) == "cooking"

    # Ten minutes before the checkpoint it asks for a reading, with a reply field.
    await advance(hass, freezer, 10)
    assert status(hass) == "attention"
    assert hass.states.get(ACTION_REQUIRED).state == "on"
    assert "Read the core temperature" in hass.states.get("sensor.ribbe_status").attributes["action"]
    request = sent(phone)[-1]
    assert request["data"]["tag"] == "ribbesteker_reading"
    assert request["data"]["actions"][0]["behavior"] == "textInput"

    # Entered through the service: the helper is set, and the request goes away.
    await record(hass, 52.5)
    assert hass.states.get(HELPER).state == "52.5"
    assert status(hass) == "cooking"
    assert phone[-1].data == {"message": "clear_notification", "data": {"tag": "ribbesteker_reading"}}

    # The checkpoint uses the hand reading.
    await advance(hass, freezer, 11)
    assert coordinator.engine.state.phase == "slow"
    assert coordinator.engine.state.checkpoint_core == 52.5


async def test_a_reply_on_the_phone_records_the_reading(hass: HomeAssistant, freezer):
    entry, _ = await setup_manual(hass)
    await press(hass, "start")
    await press(hass, "oven_set")
    await advance(hass, freezer, 50)
    assert status(hass) == "attention"
    hass.bus.async_fire(
        "mobile_app_notification_action", {"action": "RIBBESTEKER_READING", "reply_text": "61,5 °C"}
    )
    await hass.async_block_till_done()
    assert hass.states.get(HELPER).state == "61.5"
    assert status(hass) == "cooking"

    # Not a number: ignored, nothing changes.
    hass.bus.async_fire(
        "mobile_app_notification_action", {"action": "RIBBESTEKER_READING", "reply_text": "hot"}
    )
    await hass.async_block_till_done()
    assert hass.states.get(HELPER).state == "61.5"


async def test_record_is_refused_for_a_real_probe(hass: HomeAssistant, loaded):
    with pytest.raises(ServiceValidationError, match="not a helper"):
        await record(hass, 50)


async def test_record_rejects_a_value_out_of_range(hass: HomeAssistant):
    await setup_manual(hass)
    with pytest.raises(Exception, match="temperature"):
        await record(hass, 500)


async def test_a_restored_helper_value_is_not_a_new_reading(hass: HomeAssistant, freezer):
    entry, _ = await setup_manual(hass)
    await press(hass, "start")
    await press(hass, "oven_set")
    tracker = entry.runtime_data.engine.tracker
    count = len(tracker.to_dict()["readings"])
    # The helper comes back, as after a restart: from nothing, and from unavailable.
    hass.states.async_remove(HELPER)
    hass.states.async_set(HELPER, "48.0", {"unit_of_measurement": "°C"})
    hass.states.async_set(HELPER, "unavailable")
    hass.states.async_set(HELPER, "48.0", {"unit_of_measurement": "°C"})
    await hass.async_block_till_done()
    assert len(tracker.to_dict()["readings"]) == count
    # Reloading reads nothing either.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    last = entry.runtime_data.engine.tracker.last_reading
    assert last is None or last.temp != 48.0
