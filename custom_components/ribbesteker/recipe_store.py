"""The recipes: built-in ones from files, the user's own in HA storage (PLAN.md §9.4)."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .const import RECIPE_STORAGE_KEY, RECIPE_STORAGE_VERSION
from .core.builtin import NRK_RIBBE_ID, load_builtin_recipes
from .core.recipe import MAX_OVEN_TEMP, Recipe
from .core.recipe_schema import RecipeError, parse_recipe, recipe_to_dict

_LOGGER = logging.getLogger(__name__)

DEFAULT_RECIPE_ID = NRK_RIBBE_ID
MAX_ID_LENGTH = 64


class RecipeStoreError(Exception):
    """A store rule was broken, e.g. writing over a built-in recipe."""


class RecipeStore:
    """Built-in recipes are read-only. Own recipes are stored normalised."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, RECIPE_STORAGE_VERSION, RECIPE_STORAGE_KEY)
        self._builtin: dict[str, Recipe] = {}
        # The stored JSON, kept even if it no longer parses, so nothing is lost.
        self._own_data: dict[str, dict[str, Any]] = {}
        self._own: dict[str, Recipe] = {}
        self._listeners: list[Callable[[], None]] = []

    async def async_load(self) -> None:
        self._builtin = dict(await self._hass.async_add_executor_job(load_builtin_recipes))
        stored = await self._store.async_load() or {}
        self._own_data = dict(stored.get("recipes", {}))
        self._own = {}
        for recipe_id, data in self._own_data.items():
            try:
                self._own[recipe_id] = parse_recipe(data)
            except RecipeError as err:
                _LOGGER.warning("Stored recipe %s is invalid and is not offered: %s", recipe_id, err)

    # ----- queries -----------------------------------------------------------

    @property
    def recipes(self) -> dict[str, Recipe]:
        """Every usable recipe by id, built-in first."""
        return {**self._builtin, **self._own}

    def get(self, recipe_id: str) -> Recipe:
        recipe = self.recipes.get(recipe_id)
        if recipe is None:
            raise KeyError(recipe_id)
        return recipe

    def is_builtin(self, recipe_id: str) -> bool:
        return recipe_id in self._builtin

    def exists(self, recipe_id: str) -> bool:
        return recipe_id in self._builtin or recipe_id in self._own_data

    @property
    def default_id(self) -> str:
        if DEFAULT_RECIPE_ID in self.recipes:
            return DEFAULT_RECIPE_ID
        return next(iter(self.recipes))

    # ----- changes -----------------------------------------------------------

    async def async_save(self, data: Any, max_oven_temp: float = MAX_OVEN_TEMP) -> Recipe:
        """Validate and save an own recipe (create or update). Raises ``RecipeError``."""
        recipe = parse_recipe(data, max_oven_temp)
        if self.is_builtin(recipe.id):
            raise RecipeStoreError(f"{recipe.id} is a built-in recipe; save a copy with a new id")
        await self._put(recipe)
        return recipe

    async def async_import(
        self, data: Any, on_conflict: str, max_oven_temp: float = MAX_OVEN_TEMP
    ) -> Recipe:
        """Import recipe JSON. ``on_conflict`` is "replace" or "keep_both"."""
        recipe = parse_recipe(data, max_oven_temp)
        if self.exists(recipe.id):
            if on_conflict == "keep_both":
                recipe = parse_recipe({**recipe_to_dict(recipe), "id": self._free_id(recipe.id)})
            elif on_conflict != "replace":
                raise RecipeStoreError(f"Unknown on_conflict: {on_conflict}")
            elif self.is_builtin(recipe.id):
                raise RecipeStoreError(f"{recipe.id} is a built-in recipe and cannot be replaced")
        await self._put(recipe)
        return recipe

    async def async_delete(self, recipe_id: str) -> None:
        """Delete an own recipe. A running cook has its own copy and is not affected."""
        if self.is_builtin(recipe_id):
            raise RecipeStoreError(f"{recipe_id} is a built-in recipe")
        if recipe_id not in self._own_data:
            raise KeyError(recipe_id)
        del self._own_data[recipe_id]
        self._own.pop(recipe_id, None)
        await self._async_write()

    async def _put(self, recipe: Recipe) -> None:
        self._own_data[recipe.id] = recipe_to_dict(recipe)
        self._own[recipe.id] = recipe
        await self._async_write()

    async def _async_write(self) -> None:
        await self._store.async_save({"recipes": self._own_data})
        for listener in list(self._listeners):
            listener()

    def _free_id(self, recipe_id: str) -> str:
        n = 2
        while True:
            suffix = f"_{n}"
            candidate = recipe_id[: MAX_ID_LENGTH - len(suffix)] + suffix
            if not self.exists(candidate):
                return candidate
            n += 1

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        """Call ``listener`` when the recipes change."""
        self._listeners.append(listener)

        def remove() -> None:
            self._listeners.remove(listener)

        return remove
