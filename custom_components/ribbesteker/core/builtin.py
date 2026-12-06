"""The built-in recipes, shipped as JSON in ``custom_components/ribbesteker/recipes/``.

Reading files blocks, so the HA layer must call these from an executor.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Dict

from .recipe import Recipe
from .recipe_schema import load_recipe_file

BUILTIN_DIR = Path(__file__).resolve().parent.parent / "recipes"
NRK_RIBBE_ID = "nrk_langtidsstekt_ribbe"


@lru_cache(maxsize=1)
def load_builtin_recipes() -> Dict[str, Recipe]:
    """Every built-in recipe by id. Raises ``RecipeError`` if one is invalid."""
    recipes: Dict[str, Recipe] = {}
    for path in sorted(BUILTIN_DIR.glob("*.json")):
        recipe = load_recipe_file(path)
        if recipe.id in recipes:
            raise ValueError(f"Two built-in recipes have the id {recipe.id}")
        recipes[recipe.id] = recipe
    return recipes


def nrk_ribbe() -> Recipe:
    return load_builtin_recipes()[NRK_RIBBE_ID]
