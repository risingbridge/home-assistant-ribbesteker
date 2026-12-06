"""Fixtures for the Home Assistant tests."""

from __future__ import annotations

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant

from custom_components.ribbesteker.const import (
    CONF_NAME,
    CONF_NOTIFY,
    CONF_PERSISTENT,
    CONF_PROBE,
    DEFAULT_OPTIONS,
    DOMAIN,
)

PROBE = "sensor.probe"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


def set_probe(hass: HomeAssistant, value: float | str, unit: str = "°C") -> None:
    hass.states.async_set(
        PROBE, str(value), {"unit_of_measurement": unit, "device_class": "temperature"}
    )


@pytest.fixture
def entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Ribbe",
        data={
            CONF_NAME: "Ribbe",
            CONF_PROBE: PROBE,
            CONF_NOTIFY: [],
            CONF_PERSISTENT: True,
        },
        options=dict(DEFAULT_OPTIONS),
    )


@pytest.fixture
async def loaded(hass: HomeAssistant, entry: MockConfigEntry) -> MockConfigEntry:
    set_probe(hass, 10.0)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
