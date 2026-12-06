"""Done and Oven set from a companion-app notification (M6)."""

from __future__ import annotations

from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from homeassistant.core import HomeAssistant

from custom_components.ribbesteker.const import (
    CONF_NAME,
    CONF_NOTIFY,
    CONF_PERSISTENT,
    CONF_PROBE,
    DEFAULT_OPTIONS,
    DOMAIN,
)

from .conftest import PROBE, set_probe
from .test_cook import advance, press, status


async def setup_with_phone(hass: HomeAssistant) -> tuple[MockConfigEntry, list, list]:
    phone = async_mock_service(hass, "notify", "mobile_app_phone")
    other = async_mock_service(hass, "notify", "family_chat")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Ribbe",
        data={
            CONF_NAME: "Ribbe",
            CONF_PROBE: PROBE,
            CONF_NOTIFY: ["notify.mobile_app_phone", "notify.family_chat"],
            CONF_PERSISTENT: False,
        },
        options=dict(DEFAULT_OPTIONS),
    )
    set_probe(hass, 10.0)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry, phone, other


def press_on_phone(hass: HomeAssistant, action: str) -> None:
    hass.bus.async_fire("mobile_app_notification_action", {"action": action})


async def test_buttons_on_the_phone(hass: HomeAssistant, freezer):
    entry, phone, other = await setup_with_phone(hass)
    await press(hass, "start")

    # A manual oven: "Oven set" on the phone, none for the other notify service.
    oven_note = phone[-1].data
    assert oven_note["data"]["actions"] == [{"action": "RIBBESTEKER_OVEN_SET", "title": "Oven set"}]
    assert "actions" not in other[-1].data["data"]
    press_on_phone(hass, "RIBBESTEKER_OVEN_SET")
    await hass.async_block_till_done()
    assert entry.runtime_data.oven_pending is None
    assert phone[-1].data == {"message": "clear_notification", "data": {"tag": "ribbesteker_oven"}}

    # After render, the flip: Done names its step.
    await advance(hass, freezer, 61, probe=70.0)
    assert status(hass) == "attention"
    step = next(c.data for c in reversed(phone) if c.data["message"] != "clear_notification")
    assert step["data"]["actions"] == [{"action": "RIBBESTEKER_DONE:slow", "title": "Done"}]

    # A press meant for an earlier step does nothing; the right one confirms.
    press_on_phone(hass, "RIBBESTEKER_DONE:render")
    press_on_phone(hass, "SOMETHING_ELSE")
    await hass.async_block_till_done()
    assert entry.runtime_data.engine.state.action_pending
    press_on_phone(hass, "RIBBESTEKER_DONE:slow")
    await hass.async_block_till_done()
    assert not entry.runtime_data.engine.state.action_pending
    assert phone[-1].data == {"message": "clear_notification", "data": {"tag": "ribbesteker_action"}}

    # Pressed twice (two phones): the second press does nothing.
    press_on_phone(hass, "RIBBESTEKER_DONE:slow")
    await hass.async_block_till_done()
    assert entry.runtime_data.engine.state.phase == "slow"
