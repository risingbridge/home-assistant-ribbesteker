"""The status-light blueprint (M6), run by Home Assistant's own automation integration."""

from __future__ import annotations

import asyncio
import shutil
from datetime import timedelta
from pathlib import Path

from pytest_homeassistant_custom_component.common import async_fire_time_changed, async_mock_service

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

BLUEPRINT = Path(__file__).parents[2] / "blueprints" / "automation" / "ribbesteker" / "status_light.yaml"
STATUS = "sensor.ribbe_status"


async def test_status_light(hass: HomeAssistant, freezer):
    target = Path(hass.config.path("blueprints", "automation", "ribbesteker"))
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy(BLUEPRINT, target / BLUEPRINT.name)
    on = async_mock_service(hass, "light", "turn_on")
    off = async_mock_service(hass, "light", "turn_off")
    hass.states.async_set(STATUS, "idle", {"urgent": False})

    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "id": "ribbe_light",
                "use_blueprint": {
                    "path": "ribbesteker/status_light.yaml",
                    "input": {"light_target": {"entity_id": "light.kitchen"}, "off_after_done": 10},
                },
            }
        },
    )
    await hass.async_block_till_done()
    assert len(hass.states.async_all("automation")) == 1

    async def status(state: str, urgent: bool = False) -> None:
        hass.states.async_set(STATUS, state, {"urgent": urgent})
        await hass.async_block_till_done()

    await status("cooking")
    assert on[-1].data == {"entity_id": ["light.kitchen"], "rgb_color": [255, 120, 0], "brightness_pct": 80}

    await status("attention")
    assert on[-1].data["flash"] == "short" and on[-1].data["rgb_color"] == [255, 200, 0]
    await status("attention", urgent=True)  # only the attribute changes
    assert on[-1].data["flash"] == "long"

    await status("problem")
    assert on[-1].data["flash"] == "long" and on[-1].data["rgb_color"] == [255, 0, 0]

    # Done: green, then off after the set time.
    # (Waiting for everything to finish would wait for the delay, so the clock moves first.)
    hass.states.async_set(STATUS, "done", {"urgent": False})
    for _ in range(5):
        await asyncio.sleep(0)
    assert on[-1].data == {"entity_id": ["light.kitchen"], "rgb_color": [0, 200, 0], "brightness_pct": 80}
    assert not off
    freezer.tick(timedelta(minutes=11))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert off[-1].data == {"entity_id": ["light.kitchen"]}

    await status("idle")
    assert len(off) == 2
