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
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "oven"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"oven_kind": "manual"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Ribbe"
    assert result["data"]["oven_kind"] == "manual"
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


async def _to_oven_step(hass: HomeAssistant):
    set_probe(hass, 10.0)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Ribbe", "probe_entity": PROBE}
    )


async def test_flow_with_oven_entities_and_programs(hass: HomeAssistant):
    hass.states.async_set("number.oven_target", "0")
    hass.states.async_set("select.oven_program", "Off", {"options": ["Off", "Conventional", "True fan", "Grill"]})
    hass.states.async_set("switch.oven", "off")
    result = await _to_oven_step(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"oven_kind": "entities"})
    assert result["step_id"] == "oven_entities"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"oven_setpoint": "number.oven_target", "oven_mode": "select.oven_program", "oven_power": "switch.oven"},
    )
    assert result["step_id"] == "oven_modes"
    # A grill program is refused.
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"conventional": "Grill", "fan": "True fan"}
    )
    assert result["errors"] == {"conventional": "grill_not_allowed"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"conventional": "Conventional", "fan": "True fan", "off": "Off"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["mode_map"] == {"conventional": "Conventional", "fan": "True fan", "off": "Off"}
    assert result["data"]["oven_power"] == "switch.oven"
    await hass.async_block_till_done()
    assert hass.states.get("switch.ribbe_oven_control").state == "on"


async def test_flow_refuses_an_oven_that_cannot_be_turned_off(hass: HomeAssistant):
    hass.states.async_set("number.oven_target", "0")
    result = await _to_oven_step(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"oven_kind": "entities"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"oven_setpoint": "number.oven_target"}
    )
    assert result["errors"] == {"base": "no_off"}


async def test_flow_with_a_script_and_reconfigure_back_to_manual(hass: HomeAssistant):
    result = await _to_oven_step(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"oven_kind": "script"})
    assert result["step_id"] == "oven_script"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"oven_script": "script.oven"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert entry.data["oven_script"] == "script.oven"

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"probe_entity": PROBE})
    assert result["step_id"] == "oven"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"oven_kind": "manual"})
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "reconfigure_successful"
    assert entry.data["oven_kind"] == "manual"
    assert "oven_script" not in entry.data


async def test_a_number_helper_as_a_manual_probe(hass: HomeAssistant):
    hass.states.async_set("input_number.core", "10", {"unit_of_measurement": "°C"})
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Ribbe", "probe_entity": "input_number.core", "probe_manual": True}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"oven_kind": "manual"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["probe_manual"] is True
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert entry.runtime_data.settings.probe_manual
    assert entry.runtime_data.probe_settable
