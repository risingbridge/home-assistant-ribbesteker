"""Parsing, validation and serialisation of recipe JSON (PLAN.md §9.3)."""

import json
from pathlib import Path

import pytest

from custom_components.ribbesteker.core.builtin import BUILTIN_DIR, nrk_ribbe
from custom_components.ribbesteker.core.recipe import EndRule
from custom_components.ribbesteker.core.recipe_schema import (
    SCHEMA_VERSION,
    RecipeError,
    load_recipe_file,
    parse_recipe,
    recipe_to_dict,
    validate_recipe,
)
from recipes_for_tests import minimal_recipe, roast_recipe


def paths(data, **kwargs):
    return [issue.path for issue in validate_recipe(data, **kwargs)]


def assert_rejected(data, path, **kwargs):
    found = paths(data, **kwargs)
    assert path in found, found


# ----- valid recipes -----------------------------------------------------------


def test_minimal_and_roast_are_valid():
    assert validate_recipe(minimal_recipe()) == []
    assert validate_recipe(roast_recipe()) == []
    roast = parse_recipe(roast_recipe())
    assert roast.phase("roast").end == EndRule.CORE
    assert roast.phase("roast").core_end.target == 56


@pytest.mark.parametrize("path", sorted(BUILTIN_DIR.glob("*.json")), ids=lambda p: p.name)
def test_builtin_files_are_valid_and_round_trip(path):
    recipe = load_recipe_file(path)
    data = recipe_to_dict(recipe)
    assert parse_recipe(json.loads(json.dumps(data))) == recipe


def test_round_trip_of_core_ended_recipe():
    recipe = parse_recipe(roast_recipe())
    assert parse_recipe(recipe_to_dict(recipe)) == recipe


def test_parse_error_lists_every_issue():
    data = minimal_recipe()
    data["name"] = ""
    data["phases"][1]["oven"]["temp"] = 400
    with pytest.raises(RecipeError) as err:
        parse_recipe(data)
    assert {i.path for i in err.value.issues} == {"name", "phases[1].oven.temp"}


def test_not_json_file(tmp_path: Path):
    path = tmp_path / "bad.json"
    path.write_text("{not json")
    with pytest.raises(RecipeError):
        load_recipe_file(path)


# ----- format and versions -----------------------------------------------------


def test_wrong_format():
    data = minimal_recipe()
    data["format"] = "something-else"
    assert_rejected(data, "format")


def test_newer_schema_version_is_rejected():
    data = minimal_recipe()
    data["schema_version"] = SCHEMA_VERSION + 1
    assert_rejected(data, "schema_version")


def test_not_an_object():
    assert paths([1, 2]) == [""]


def test_unknown_fields_are_rejected():
    data = minimal_recipe()
    data["colour"] = "red"
    data["phases"][1]["tmep"] = 180
    found = paths(data)
    assert "colour" in found
    assert "phases[1].tmep" in found


def test_bad_ids():
    data = minimal_recipe()
    data["id"] = "Not OK"
    assert_rejected(data, "id")
    data = minimal_recipe()
    data["phases"][1]["id"] = "done"
    assert_rejected(data, "phases[1].id")
    data = minimal_recipe()
    data["phases"][2]["id"] = "roast"
    assert_rejected(data, "phases[2].id")


# ----- oven safety ---------------------------------------------------------------


def test_oven_above_limit():
    data = minimal_recipe()
    data["phases"][1]["oven"]["temp"] = 211
    assert_rejected(data, "phases[1].oven.temp")


def test_installation_limit_is_respected():
    data = minimal_recipe()
    assert_rejected(data, "phases[1].oven.temp", max_oven_temp=170)
    # A higher installation limit can never raise the hard ceiling.
    data["phases"][1]["oven"]["temp"] = 250
    assert_rejected(data, "phases[1].oven.temp", max_oven_temp=300)


@pytest.mark.parametrize("mode", ["grill", "broil", "OFF", 3])
def test_grill_and_unknown_modes_are_rejected(mode):
    data = minimal_recipe()
    data["phases"][1]["oven"]["mode"] = mode
    assert_rejected(data, "phases[1].oven.mode")


def test_oven_as_unknown_text():
    data = minimal_recipe()
    data["phases"][1]["oven"] = "grill"
    assert_rejected(data, "phases[1].oven")


def test_last_phase_must_turn_the_oven_off():
    data = minimal_recipe()
    data["phases"][2]["oven"] = "keep"
    assert_rejected(data, "phases[2].oven")


def test_confirm_with_oven_on_needs_deadline():
    data = minimal_recipe()
    del data["phases"][0]["deadline_minutes"]
    assert_rejected(data, "phases[0].deadline_minutes")


def test_deadline_next_needs_oven_off_next():
    data = minimal_recipe()
    data["phases"].insert(
        2,
        {
            "id": "wait",
            "name": "Wait",
            "oven": "keep",
            "end": "confirm",
            "nominal_minutes": 5,
            "deadline_minutes": 10,
            "on_deadline": "next",
            "action": {"text": "Check it", "needs_confirm": True},
        },
    )
    assert validate_recipe(data) == []  # the next phase (rest) turns the oven off
    data["phases"][3]["oven"] = {"temp": 100, "mode": "fan"}
    data["phases"].append({"id": "end", "name": "End", "oven": "off", "duration_minutes": 1})
    assert_rejected(data, "phases[2].on_deadline")


def test_starting_phase_cannot_move_on_by_itself():
    data = minimal_recipe()
    data["phases"][0]["on_deadline"] = "next"
    assert_rejected(data, "phases[0].on_deadline")


def test_deadline_only_on_confirm_phases():
    data = minimal_recipe()
    data["phases"][1]["deadline_minutes"] = 10
    assert_rejected(data, "phases[1].deadline_minutes")


# ----- structure ----------------------------------------------------------------


def test_exactly_one_starting_phase():
    data = minimal_recipe()
    data["phases"][0]["starts_cook"] = False
    assert "phases" in paths(data)


def test_before_start_phases_come_first():
    data = minimal_recipe()
    data["phases"].insert(2, {"id": "late", "name": "Late", "before_start": {"lead_minutes": 5}})
    assert "phases[2].before_start" in paths(data)


def test_lead_times_must_fall():
    data = minimal_recipe()
    data["phases"].insert(
        0, {"id": "early", "name": "Early", "before_start": {"lead_minutes": 10}}
    )
    assert_rejected(data, "phases[1].before_start.lead_minutes")


def test_needs_a_cook_phase():
    data = minimal_recipe()
    data["phases"] = data["phases"][:1]
    assert "phases" in paths(data)


def test_timed_phase_needs_duration():
    data = minimal_recipe()
    del data["phases"][1]["duration_minutes"]
    assert_rejected(data, "phases[1].duration_minutes")


@pytest.mark.parametrize("value", [0, -5, "60", True])
def test_bad_durations(value):
    data = minimal_recipe()
    data["phases"][1]["duration_minutes"] = value
    assert_rejected(data, "phases[1].duration_minutes")


def test_more_than_24_hours():
    data = minimal_recipe()
    data["phases"][1]["duration_minutes"] = 25 * 60
    assert "phases" in paths(data)


# ----- core-ended phases -----------------------------------------------------------


def test_core_end_needs_max_and_nominal():
    data = roast_recipe()
    del data["phases"][1]["end"]["max_minutes"]
    assert_rejected(data, "phases[1].end.max_minutes")
    data = roast_recipe()
    del data["phases"][1]["nominal_minutes"]
    assert_rejected(data, "phases[1].nominal_minutes")


def test_core_end_min_not_above_max():
    data = roast_recipe()
    data["phases"][1]["end"]["min_minutes"] = 200
    assert_rejected(data, "phases[1].end.min_minutes")


def test_core_target_must_be_below_oven():
    data = roast_recipe()
    data["phases"][1]["end"]["core_at_least"] = 120
    assert_rejected(data, "phases[1].end.core_at_least")


def test_checkpoint_cannot_set_a_core_ended_phase():
    data = roast_recipe()
    data["phases"].insert(
        1,
        {
            "id": "sear",
            "name": "Sear",
            "oven": {"temp": 200, "mode": "fan"},
            "duration_minutes": 10,
            "checkpoint": {
                "sets_duration_of": "roast",
                "table": [[20, 90], [40, 60]],
                "min_minutes": 30,
                "max_minutes": 120,
            },
        },
    )
    assert_rejected(data, "phases[1].checkpoint.sets_duration_of")


# ----- checkpoints, guards and estimates -----------------------------------------


def test_checkpoint_must_point_forward_at_a_known_phase():
    data = recipe_to_dict(nrk_ribbe())
    data["phases"][2]["checkpoint"]["sets_duration_of"] = "nothing"
    assert_rejected(data, "phases[2].checkpoint.sets_duration_of")
    data["phases"][2]["checkpoint"]["sets_duration_of"] = "render"
    assert_rejected(data, "phases[2].checkpoint.sets_duration_of")


def test_checkpoint_table_must_be_sorted():
    data = recipe_to_dict(nrk_ribbe())
    data["phases"][2]["checkpoint"]["table"] = [[70, 240], [50, 330]]
    assert_rejected(data, "phases[2].checkpoint.table")


def test_checkpoint_table_needs_two_points():
    data = recipe_to_dict(nrk_ribbe())
    data["phases"][2]["checkpoint"]["table"] = [[70, 240]]
    assert_rejected(data, "phases[2].checkpoint.table")


def test_exit_guard_extension_at_least_one_step():
    data = recipe_to_dict(nrk_ribbe())
    data["phases"][3]["exit_guard"]["max_extension_minutes"] = 5
    assert_rejected(data, "phases[3].exit_guard.max_extension_minutes")


def test_default_estimate_must_exist():
    data = recipe_to_dict(nrk_ribbe())
    data["default_estimate"] = "huge"
    assert_rejected(data, "default_estimate")


def test_estimate_ids_unique():
    data = recipe_to_dict(nrk_ribbe())
    data["estimates"][1]["id"] = "thin"
    assert_rejected(data, "estimates[1].id")
