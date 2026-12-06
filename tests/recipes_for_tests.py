"""Small recipes for tests, as JSON data (fresh copies every call)."""

from custom_components.ribbesteker.core.recipe_schema import FORMAT


def minimal_recipe() -> dict:
    """The smallest valid recipe: prepare, roast for an hour, rest."""
    return {
        "format": FORMAT,
        "schema_version": 1,
        "id": "test",
        "name": "Test",
        "phases": [
            {
                "id": "prep",
                "name": "Prep",
                "oven": {"temp": 180, "mode": "fan"},
                "before_start": {"lead_minutes": 15},
                "starts_cook": True,
                "end": "confirm",
                "nominal_minutes": 15,
                "deadline_minutes": 60,
                "on_deadline": "oven_off",
                "action": {"text": "Put it in", "needs_confirm": True},
            },
            {
                "id": "roast",
                "name": "Roast",
                "oven": {"temp": 180, "mode": "fan"},
                "duration_minutes": 60,
            },
            {"id": "rest", "name": "Rest", "oven": "off", "duration_minutes": 10},
        ],
    }


def roast_recipe() -> dict:
    """A roast that ends when the core reaches 56 °C."""
    return {
        "format": FORMAT,
        "schema_version": 1,
        "id": "roast_beef",
        "name": "Roast beef",
        "phases": [
            {
                "id": "prep",
                "name": "Preheat",
                "oven": {"temp": 120, "mode": "fan"},
                "before_start": {"lead_minutes": 20},
                "starts_cook": True,
                "end": "confirm",
                "nominal_minutes": 20,
                "deadline_minutes": 80,
                "on_deadline": "oven_off",
                "action": {"text": "Put the roast in", "needs_confirm": True},
            },
            {
                "id": "roast",
                "name": "Roast",
                "oven": {"temp": 120, "mode": "fan"},
                "end": {"core_at_least": 56, "min_minutes": 30, "max_minutes": 180},
                "nominal_minutes": 90,
                "expected_core_at_end": 56,
            },
            {
                "id": "rest",
                "name": "Rest",
                "oven": "off",
                "duration_minutes": 15,
                "action": {"text": "Take the roast out", "needs_confirm": True},
            },
        ],
    }
