"""Websocket API for recipes and the cook (PLAN.md §9.7). Every command is admin-only
for now."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import dt as dt_util

from .core.engine import CookError, Event, EventKind
from .core.recipe import MAX_OVEN_TEMP, Recipe
from .core.recipe_schema import RecipeError, parse_recipe, recipe_to_dict, validate_recipe
from .const import SIGNAL_UPDATE
from .cook_view import cook_state
from .core.simulator import SimUser, simulate
from .data import DATA_KEY
from .dry_run import food_k
from .recipe_store import RecipeStoreError

ERR_INVALID_RECIPE = "invalid_recipe"
ERR_NOT_ALLOWED = "not_allowed"

# The simulated curves are sent at this resolution.
CURVE_STEP = timedelta(minutes=5)


@callback
def async_register_websocket_commands(hass: HomeAssistant) -> None:
    for command in (
        ws_list,
        ws_get,
        ws_validate,
        ws_save,
        ws_delete,
        ws_import,
        ws_export,
        ws_simulate,
        ws_cook_subscribe,
        ws_cook_select,
        ws_cook_oven_control,
    ):
        websocket_api.async_register_command(hass, command)


def _max_oven_temp(hass: HomeAssistant) -> float:
    coordinator = hass.data[DATA_KEY].coordinator
    return coordinator.settings.oven_ceiling if coordinator is not None else MAX_OVEN_TEMP


def _in_use(hass: HomeAssistant) -> str | None:
    coordinator = hass.data[DATA_KEY].coordinator
    if coordinator is None or not coordinator.engine.is_active or coordinator.engine.recipe is None:
        return None
    return coordinator.engine.recipe.id


def _issues(err: RecipeError) -> list[dict[str, str]]:
    return [{"path": issue.path, "message": issue.message} for issue in err.issues]


def _send_recipe_error(connection: websocket_api.ActiveConnection, msg_id: int, err: RecipeError) -> None:
    issues = _issues(err)
    message = "; ".join(f"{i['path'] or 'recipe'}: {i['message']}" for i in issues)
    connection.send_error(msg_id, ERR_INVALID_RECIPE, message)


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "ribbesteker/recipes/list"})
@callback
def ws_list(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    store = hass.data[DATA_KEY].recipes
    in_use = _in_use(hass)
    connection.send_result(
        msg["id"],
        {
            "recipes": [
                {
                    "id": recipe.id,
                    "name": recipe.name,
                    "description": recipe.description,
                    "language": recipe.language,
                    "builtin": store.is_builtin(recipe.id),
                    "in_use": recipe.id == in_use,
                }
                for recipe in store.recipes.values()
            ]
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): "ribbesteker/recipes/get", vol.Required("recipe_id"): str}
)
@callback
def ws_get(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    store = hass.data[DATA_KEY].recipes
    try:
        recipe = store.get(msg["recipe_id"])
    except KeyError:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Unknown recipe")
        return
    connection.send_result(
        msg["id"],
        {
            "recipe": recipe_to_dict(recipe),
            "builtin": store.is_builtin(recipe.id),
            "in_use": recipe.id == _in_use(hass),
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): "ribbesteker/recipes/validate", vol.Required("recipe"): dict}
)
@callback
def ws_validate(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    issues = validate_recipe(msg["recipe"], _max_oven_temp(hass))
    connection.send_result(
        msg["id"],
        {"valid": not issues, "issues": [{"path": i.path, "message": i.message} for i in issues]},
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): "ribbesteker/recipes/save", vol.Required("recipe"): dict}
)
@websocket_api.async_response
async def ws_save(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    store = hass.data[DATA_KEY].recipes
    try:
        recipe = await store.async_save(msg["recipe"], _max_oven_temp(hass))
    except RecipeError as err:
        _send_recipe_error(connection, msg["id"], err)
        return
    except RecipeStoreError as err:
        connection.send_error(msg["id"], ERR_NOT_ALLOWED, str(err))
        return
    connection.send_result(msg["id"], {"recipe_id": recipe.id})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): "ribbesteker/recipes/delete", vol.Required("recipe_id"): str}
)
@websocket_api.async_response
async def ws_delete(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    store = hass.data[DATA_KEY].recipes
    try:
        await store.async_delete(msg["recipe_id"])
    except KeyError:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Unknown recipe")
        return
    except RecipeStoreError as err:
        connection.send_error(msg["id"], ERR_NOT_ALLOWED, str(err))
        return
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "ribbesteker/recipes/import",
        vol.Required("recipe"): dict,
        vol.Optional("on_conflict", default="keep_both"): vol.In(["replace", "keep_both"]),
    }
)
@websocket_api.async_response
async def ws_import(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    store = hass.data[DATA_KEY].recipes
    try:
        recipe = await store.async_import(msg["recipe"], msg["on_conflict"], _max_oven_temp(hass))
    except RecipeError as err:
        _send_recipe_error(connection, msg["id"], err)
        return
    except RecipeStoreError as err:
        connection.send_error(msg["id"], ERR_NOT_ALLOWED, str(err))
        return
    connection.send_result(msg["id"], {"recipe_id": recipe.id})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): "ribbesteker/recipes/export", vol.Required("recipe_id"): str}
)
@callback
def ws_export(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    try:
        recipe = hass.data[DATA_KEY].recipes.get(msg["recipe_id"])
    except KeyError:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Unknown recipe")
        return
    connection.send_result(msg["id"], {"filename": f"{recipe.id}.json", "recipe": recipe_to_dict(recipe)})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "ribbesteker/recipes/simulate",
        vol.Exclusive("recipe_id", "recipe"): str,
        vol.Exclusive("recipe", "recipe"): dict,
        vol.Optional("estimate"): str,
        vol.Optional("start_core", default=10.0): vol.Coerce(float),
    }
)
@websocket_api.async_response
async def ws_simulate(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Simulate a cook of a stored recipe, or of unsaved recipe JSON (the editor's preview)."""
    max_temp = _max_oven_temp(hass)
    try:
        if "recipe" in msg:
            recipe = parse_recipe(msg["recipe"], max_temp)
        else:
            recipe = hass.data[DATA_KEY].recipes.get(msg.get("recipe_id", hass.data[DATA_KEY].recipes.default_id))
    except RecipeError as err:
        _send_recipe_error(connection, msg["id"], err)
        return
    except KeyError:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Unknown recipe")
        return
    try:
        result = await hass.async_add_executor_job(
            run_simulation, recipe, msg.get("estimate"), msg["start_core"], dt_util.utcnow()
        )
    except CookError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
        return
    connection.send_result(msg["id"], result)


def run_simulation(
    recipe: Recipe, estimate_id: str | None, start_core: float, begin: datetime
) -> dict[str, Any]:
    """A cook from ``begin`` with the food in at once. Blocking: run in an executor.

    The food's heat-up rate comes from the estimate's assumed checkpoint core, so
    "thin", "normal" and "thick" give different cooks. Without estimates a medium
    rate is used.
    """
    try:
        estimate = recipe.estimate(estimate_id)
        k = food_k(recipe, estimate_id, start_core)
    except KeyError as err:
        raise CookError(f"Unknown estimate: {estimate_id}") from err
    result = simulate(
        begin,
        recipe=recipe,
        food_k=k,
        start_core=start_core,
        estimate=estimate.id if estimate else None,
        # A preview of the recipe: the probe stays put. The default user moves it in
        # the NRK recipe's "slow" phase to test the probe_moved alert, which would show
        # up as a warning here.
        user=SimUser(probe_moved_phase=None),
    )
    end = result.finished_at or (result.trace[-1].at if result.trace else begin)

    def minutes(at: datetime) -> float:
        return round((at - begin).total_seconds() / 60, 1)

    curve: list[list[float | None]] = []
    next_at = begin
    for point in result.trace:
        if point.at >= next_at:
            curve.append([minutes(point.at), round(point.core, 1), round(point.oven_temp, 1)])
            next_at = point.at + CURVE_STEP

    events: list[Event] = result.events
    return {
        "recipe_id": recipe.id,
        "estimate": estimate.id if estimate else None,
        "start": begin.isoformat(),
        "finished_at": result.finished_at.isoformat() if result.finished_at else None,
        "total_minutes": minutes(end),
        "timeline": [
            {
                "phase": entry.phase,
                "name": entry.name,
                "start_minutes": minutes(entry.start),
                "end_minutes": minutes(entry.end) if entry.end else None,
            }
            for entry in result.engine.timeline(end)
        ],
        "curve": {"columns": ["minutes", "core", "oven"], "points": curve},
        "alerts": sorted({e.alert.value for e in events if e.kind == EventKind.ALERT and e.alert}),
        "durations": {k: v.total_seconds() / 60 for k, v in result.engine.state.durations.items()},
    }


# ----- the cook (the panel's Cook tab) -------------------------------------------------


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "ribbesteker/cook/subscribe"})
@callback
def ws_cook_subscribe(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """The cook state now and on every change.

    Each message is the whole state, except the history: the first message (and the
    first after the history starts over) has ``history.reset`` and every point; later
    ones only the new points.
    """
    sent: dict[str, Any] = {"id": None, "last": None}

    @callback
    def push() -> None:
        coordinator = hass.data[DATA_KEY].coordinator
        if coordinator is None:
            connection.send_message(websocket_api.event_message(msg["id"], {"configured": False}))
            sent["id"] = None
            return
        reset = sent["id"] != (id(coordinator), coordinator.history_id)
        points = coordinator.history
        if not reset and sent["last"] is not None:
            points = [p for p in points if p[0] > sent["last"]]
        state = cook_state(coordinator)
        state["history"] = {"reset": reset, "points": points}
        sent["id"] = (id(coordinator), coordinator.history_id)
        if coordinator.history:
            sent["last"] = coordinator.history[-1][0]
        elif reset:
            sent["last"] = None
        connection.send_message(websocket_api.event_message(msg["id"], state))

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(hass, SIGNAL_UPDATE, push)
    connection.send_result(msg["id"])
    push()


def _coordinator_or_error(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg_id: int):
    coordinator = hass.data[DATA_KEY].coordinator
    if coordinator is None:
        connection.send_error(msg_id, ERR_NOT_ALLOWED, "Ribbesteker is not set up")
    return coordinator


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "ribbesteker/cook/select",
        vol.Optional("recipe"): str,
        vol.Optional("estimate"): str,
        vol.Optional("start_time"): vol.Any(None, str),
    }
)
@callback
def ws_cook_select(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Choose the recipe, estimate and start time of the next cook (as the entities do)."""
    coordinator = _coordinator_or_error(hass, connection, msg["id"])
    if coordinator is None:
        return
    try:
        if "recipe" in msg:
            coordinator.select_recipe(msg["recipe"])
        if "estimate" in msg:
            coordinator.select_estimate(msg["estimate"])
        if "start_time" in msg:
            start = msg["start_time"]
            parsed = dt_util.parse_datetime(start) if start else None
            if start and parsed is None:
                raise ServiceValidationError(f"Not a time: {start}")
            if parsed is not None and parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=dt_util.get_default_time_zone())
            coordinator.set_start_time(dt_util.as_utc(parsed) if parsed else None)
    except ServiceValidationError as err:
        connection.send_error(msg["id"], ERR_NOT_ALLOWED, str(err))
        return
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): "ribbesteker/cook/oven_control", vol.Required("enabled"): bool}
)
@callback
def ws_cook_oven_control(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """The same as switch.ribbe_oven_control."""
    coordinator = _coordinator_or_error(hass, connection, msg["id"])
    if coordinator is None:
        return
    try:
        coordinator.set_oven_control(msg["enabled"])
    except ServiceValidationError as err:
        connection.send_error(msg["id"], ERR_NOT_ALLOWED, str(err))
        return
    connection.send_result(msg["id"])
