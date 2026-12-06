"""The recipe and the estimate (e.g. thin, normal, thick) for the next cook."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import RibbeCoordinator
from .core.recipe import Recipe
from .entity import RibbeEntity


async def async_setup_entry(
    hass: HomeAssistant, entry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator: RibbeCoordinator = entry.runtime_data
    async_add_entities([RecipeSelect(coordinator), EstimateSelect(coordinator)])


def _labels(recipes: dict[str, Recipe]) -> dict[str, str]:
    """Option label per recipe id. Names that clash get the id added."""
    names = [r.name for r in recipes.values()]
    return {
        r.id: r.name if names.count(r.name) == 1 else f"{r.name} ({r.id})"
        for r in recipes.values()
    }


class RecipeSelect(RibbeEntity, SelectEntity):
    """Which recipe to cook. Locked while a cook runs: the cook has its own copy."""

    def __init__(self, coordinator: RibbeCoordinator) -> None:
        super().__init__(coordinator, "recipe")

    def _all(self) -> dict[str, str]:
        labels = _labels(self.coordinator.recipes.recipes)
        recipe = self.coordinator.cook_recipe
        # A running cook's recipe may have been deleted or renamed since.
        labels.setdefault(recipe.id, recipe.name)
        return labels

    @property
    def options(self) -> list[str]:
        return list(self._all().values())

    @property
    def current_option(self) -> str | None:
        return self._all().get(self.coordinator.cook_recipe.id)

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        return {"recipe_id": self.coordinator.cook_recipe.id}

    async def async_select_option(self, option: str) -> None:
        for recipe_id, label in self._all().items():
            if label == option:
                self.coordinator.select_recipe(recipe_id)
                return
        raise ServiceValidationError(f"Unknown recipe: {option}")


class EstimateSelect(RibbeEntity, SelectEntity):
    """The recipe's guess before its checkpoint. Its options come from the recipe."""

    def __init__(self, coordinator: RibbeCoordinator) -> None:
        super().__init__(coordinator, "estimate")

    @property
    def available(self) -> bool:
        return bool(self.coordinator.cook_recipe.estimates)

    @property
    def options(self) -> list[str]:
        return [e.label for e in self.coordinator.cook_recipe.estimates]

    @property
    def current_option(self) -> str | None:
        c = self.coordinator
        recipe = c.cook_recipe
        chosen = c.engine.state.estimate if c.engine.is_active else c.selected_estimate
        try:
            estimate = recipe.estimate(chosen)
        except KeyError:
            estimate = recipe.estimate(None)
        return estimate.label if estimate else None

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        c = self.coordinator
        label = self.current_option
        ids = [e.id for e in c.cook_recipe.estimates if e.label == label]
        return {"estimate_id": ids[0] if ids else None}

    async def async_select_option(self, option: str) -> None:
        for estimate in self.coordinator.cook_recipe.estimates:
            if estimate.label == option:
                self.coordinator.select_estimate(estimate.id)
                return
        raise ServiceValidationError(f"Unknown estimate: {option}")
