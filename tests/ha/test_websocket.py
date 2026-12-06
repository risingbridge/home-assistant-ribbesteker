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
        "../cook/subscribe": {},
        "../cook/select": {"estimate": "thin"},
        "../cook/oven_control": {"enabled": False},
    }
    for n, (type_, data) in enumerate(payloads.items(), 1):
        type_ = f"ribbesteker/cook/{type_.removeprefix('../cook/')}" if type_.startswith("..") else f"ribbesteker/recipes/{type_}"
        await client.send_json({"id": n, "type": type_, **data})
        msg = await client.receive_json()
        assert msg["error"]["code"] == "unauthorized", type_


# ----- the cook ---------------------------------------------------------------------


async def test_cook_subscription(hass: HomeAssistant, loaded, hass_ws_client, freezer):
    from .conftest import set_probe
    from .test_cook import press

    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": "ribbesteker/cook/subscribe"})
    assert (await client.receive_json())["success"]
    first = (await client.receive_json())["event"]
    assert first["status"] == "idle" and first["active"] is False
    assert first["speed"] == 1 and first["dry_run"] is None
    assert first["history"] == {"reset": True, "points": []}
    recipes = {r["id"]: r for r in first["selection"]["recipes"]}
    assert [e["id"] for e in recipes[NRK_RIBBE_ID]["estimates"]] == ["thin", "normal", "thick"]
    assert first["selection"]["estimate"] == "normal"

    # Choosing the estimate goes through the same path as the select entity.
    await client.send_json({"id": 2, "type": "ribbesteker/cook/select", "estimate": "thick"})
    msgs = [await client.receive_json(), await client.receive_json()]
    result = next(m for m in msgs if m["type"] == "result")
    assert result["success"]
    assert next(m for m in msgs if m["type"] == "event")["event"]["selection"]["estimate"] == "thick"
    assert hass.states.get("select.ribbe_estimate").state == "Thick (8–9 cm)"
    await client.send_json({"id": 3, "type": "ribbesteker/cook/select", "estimate": "huge"})
    assert (await client.receive_json())["error"]["code"] == "not_allowed"
    await client.send_json({"id": 4, "type": "ribbesteker/cook/oven_control", "enabled": False})
    assert (await client.receive_json())["error"]["code"] == "not_allowed"  # no oven

    # A cook: the whole state each time, the history in parts.
    ping_ids = iter(range(100, 200))

    async def drain() -> list[dict]:
        """The events sent so far: everything before the answer to a ping."""
        ping = next(ping_ids)
        await client.send_json({"id": ping, "type": "ping"})
        events = []
        while (msg := await client.receive_json())["id"] != ping:
            events.append(msg["event"])
        return events

    await press(hass, "start")
    events = await drain()
    last = events[-1]
    assert last["active"] is True and last["phase"] == "render"
    assert last["oven"]["pending"]["text"] == "Set the oven to 170 °C, top and bottom heat."
    assert [t["phase"] for t in last["timeline"]][:2] == ["render", "slow"]
    assert len(last["expected_curve"]) > 3
    assert [e["history"]["reset"] for e in events].count(True) == 1  # a new history
    assert [p[1] for e in events for p in e["history"]["points"]] == [10.0]

    # A minute later, a new reading: only the new point is sent.
    freezer.tick(70)
    set_probe(hass, 12.5)
    await hass.async_block_till_done()
    events = await drain()
    assert events and not any(e["history"]["reset"] for e in events)
    assert [p[1] for e in events for p in e["history"]["points"]] == [12.5]

    # Unloading the entry tells the panel.
    await hass.config_entries.async_unload(loaded.entry_id)
    await hass.async_block_till_done()
    assert (await drain())[-1] == {"configured": False}
