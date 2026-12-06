"""The recipe store through the websocket API (PLAN.md §9.7)."""

from __future__ import annotations

import pytest
from pytest_homeassistant_custom_component.common import MockUser

from homeassistant.core import HomeAssistant

from custom_components.ribbesteker.const import DOMAIN
from custom_components.ribbesteker.core.builtin import NRK_RIBBE_ID

from recipes_for_tests import minimal_recipe, roast_recipe


@pytest.fixture
async def ws(hass: HomeAssistant, loaded, hass_ws_client):
    client = await hass_ws_client(hass)
    counter = iter(range(1, 10_000))

    async def call(type_: str, **data):
        await client.send_json({"id": next(counter), "type": f"ribbesteker/recipes/{type_}", **data})
        return await client.receive_json()

    return call


async def test_list_and_get_builtin(ws):
    msg = await ws("list")
    assert msg["success"]
    recipes = {r["id"]: r for r in msg["result"]["recipes"]}
    assert recipes[NRK_RIBBE_ID]["builtin"] is True
    assert recipes[NRK_RIBBE_ID]["in_use"] is False

    msg = await ws("get", recipe_id=NRK_RIBBE_ID)
    assert msg["result"]["recipe"]["phases"][0]["id"] == "tempering"
    msg = await ws("get", recipe_id="nope")
    assert not msg["success"] and msg["error"]["code"] == "not_found"


async def test_validate_reports_paths(ws):
    bad = minimal_recipe()
    bad["phases"][1]["oven"]["temp"] = 250
    msg = await ws("validate", recipe=bad)
    assert msg["result"]["valid"] is False
    assert any(i["path"] == "phases[1].oven.temp" for i in msg["result"]["issues"])
    msg = await ws("validate", recipe=minimal_recipe())
    assert msg["result"] == {"valid": True, "issues": []}


async def test_save_get_delete(ws, hass: HomeAssistant):
    msg = await ws("save", recipe=minimal_recipe())
    assert msg["success"] and msg["result"]["recipe_id"] == "test"
    msg = await ws("get", recipe_id="test")
    assert msg["result"]["builtin"] is False
    # The new recipe shows up in the recipe select.
    await hass.async_block_till_done()
    assert "Test" in hass.states.get("select.ribbe_recipe").attributes["options"]

    changed = minimal_recipe()
    changed["name"] = "Test 2"
    assert (await ws("save", recipe=changed))["success"]
    assert (await ws("get", recipe_id="test"))["result"]["recipe"]["name"] == "Test 2"

    assert (await ws("delete", recipe_id="test"))["success"]
    assert not (await ws("get", recipe_id="test"))["success"]
    assert (await ws("delete", recipe_id="test"))["error"]["code"] == "not_found"


async def test_invalid_and_builtin_saves_are_refused(ws):
    bad = minimal_recipe()
    del bad["phases"]
    msg = await ws("save", recipe=bad)
    assert msg["error"]["code"] == "invalid_recipe"

    builtin = (await ws("export", recipe_id=NRK_RIBBE_ID))["result"]["recipe"]
    msg = await ws("save", recipe=builtin)
    assert msg["error"]["code"] == "not_allowed"
    msg = await ws("delete", recipe_id=NRK_RIBBE_ID)
    assert msg["error"]["code"] == "not_allowed"


async def test_import_conflicts(ws):
    assert (await ws("import", recipe=minimal_recipe()))["result"]["recipe_id"] == "test"
    # keep_both (the default) gives the copy a new id.
    msg = await ws("import", recipe=minimal_recipe())
    assert msg["result"]["recipe_id"] == "test_2"
    changed = minimal_recipe()
    changed["name"] = "Replaced"
    msg = await ws("import", recipe=changed, on_conflict="replace")
    assert msg["result"]["recipe_id"] == "test"
    assert (await ws("get", recipe_id="test"))["result"]["recipe"]["name"] == "Replaced"

    # A built-in recipe can be imported as a copy, never replaced.
    builtin = (await ws("export", recipe_id=NRK_RIBBE_ID))["result"]["recipe"]
    assert (await ws("import", recipe=builtin, on_conflict="replace"))["error"]["code"] == "not_allowed"
    msg = await ws("import", recipe=builtin)
    assert msg["result"]["recipe_id"] == f"{NRK_RIBBE_ID}_2"


async def test_export_is_importable(ws):
    msg = await ws("export", recipe_id=NRK_RIBBE_ID)
    assert msg["result"]["filename"] == f"{NRK_RIBBE_ID}.json"
    assert msg["result"]["recipe"]["format"] == "ribbesteker-recipe"


async def test_simulate_builtin_per_estimate(ws):
    finishes = {}
    for estimate in ("thin", "normal", "thick"):
        msg = await ws("simulate", recipe_id=NRK_RIBBE_ID, estimate=estimate)
        assert msg["success"], msg
        result = msg["result"]
        finishes[estimate] = result["total_minutes"]
        assert result["timeline"][-1]["phase"] == "rest"
        assert result["curve"]["columns"] == ["minutes", "core", "oven"]
        assert len(result["curve"]["points"]) > 50
        # The built-in recipe previews without warnings: the probe stays put.
        assert result["alerts"] == []
    # Thin 6 h, normal 7 h, thick 8.5 h, give or take the confirms.
    assert finishes["thin"] < finishes["normal"] < finishes["thick"]
    assert abs(finishes["normal"] - 420) <= 15


async def test_simulate_unsaved_recipe_and_errors(ws):
    msg = await ws("simulate", recipe=roast_recipe())
    assert msg["success"], msg
    assert [e["phase"] for e in msg["result"]["timeline"]][-2:] == ["roast", "rest"]
    bad = minimal_recipe()
    del bad["phases"]
    assert (await ws("simulate", recipe=bad))["error"]["code"] == "invalid_recipe"
    msg = await ws("simulate", recipe_id=NRK_RIBBE_ID, estimate="huge")
    assert not msg["success"]


async def test_running_cook_uses_a_copy(ws, hass: HomeAssistant, loaded):
    assert (await ws("save", recipe=minimal_recipe()))["success"]
    await hass.services.async_call(DOMAIN, "start", {"recipe": "test"}, blocking=True)
    listed = {r["id"]: r for r in (await ws("list"))["result"]["recipes"]}
    assert listed["test"]["in_use"] is True

    # Editing and deleting the recipe leaves the running cook alone.
    changed = minimal_recipe()
    changed["phases"][1]["duration_minutes"] = 5
    assert (await ws("save", recipe=changed))["success"]
    assert (await ws("delete", recipe_id="test"))["success"]
    await hass.async_block_till_done()
    engine = loaded.runtime_data.engine
    assert engine.recipe.phase("roast").duration.total_seconds() == 3600
    assert hass.states.get("select.ribbe_recipe").state == "Test"


async def test_commands_are_admin_only(hass: HomeAssistant, loaded, hass_ws_client, hass_admin_user: MockUser):
    hass_admin_user.groups = []
    client = await hass_ws_client(hass)
    payloads = {
        "list": {},
        "get": {"recipe_id": NRK_RIBBE_ID},
        "export": {"recipe_id": NRK_RIBBE_ID},
        "delete": {"recipe_id": "test"},
        "save": {"recipe": minimal_recipe()},
        "import": {"recipe": minimal_recipe()},
        "validate": {"recipe": minimal_recipe()},
        "simulate": {"recipe_id": NRK_RIBBE_ID},
    }
    for n, (type_, data) in enumerate(payloads.items(), 1):
        await client.send_json({"id": n, "type": f"ribbesteker/recipes/{type_}", **data})
        msg = await client.receive_json()
        assert msg["error"]["code"] == "unauthorized", type_
