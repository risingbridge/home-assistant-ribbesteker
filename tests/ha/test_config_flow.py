from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.ribbesteker.const import DOMAIN, OPT_MAX_OVEN_TEMP, OPT_WAIT_FOR_CONFIRM

from .conftest import PROBE, set_probe


async def test_user_flow_creates_entry(hass: HomeAssistant):
    set_probe(hass, 10.0)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Ribbe", "probe_entity": PROBE, "notify_services": [], "persistent_notification": True},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Ribbe"
    assert result["data"]["probe_entity"] == PROBE
    assert result["options"][OPT_MAX_OVEN_TEMP] == 210
    await hass.async_block_till_done()
    assert hass.states.get("sensor.ribbe_status").state == "idle"


async def test_only_one_entry(hass: HomeAssistant, loaded):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_options_flow_reloads_with_new_settings(hass: HomeAssistant, loaded):
    result = await hass.config_entries.options.async_init(loaded.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "wait_for_confirm": True,
            "turn_off_on_abort": True,
            "max_oven_temp": 200,
            "probe_stale_minutes": 3,
            "probe_max_plausible": 100,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    settings = loaded.runtime_data.settings
    assert settings.oven_ceiling == 200
    assert settings.wait_for_confirm is True
    assert loaded.options[OPT_WAIT_FOR_CONFIRM] is True
