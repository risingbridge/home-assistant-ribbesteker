"""The recipe model and the built-in NRK ribbe."""

from datetime import timedelta

import pytest

from custom_components.ribbesteker.core.builtin import load_builtin_recipes, nrk_ribbe
from custom_components.ribbesteker.core.recipe import (
    DONE,
    MAX_OVEN_TEMP,
    EndRule,
    OnDeadline,
    OvenMode,
    Settings,
    clamp_oven_temp,
)

RIBBE = nrk_ribbe()
CHECKPOINT = RIBBE.phase("render").checkpoint


def hours(h: float) -> timedelta:
    return timedelta(hours=h)


@pytest.mark.parametrize(
    "core, expected",
    [
        (80.0, hours(3)),  # thin: one hour less
        (70.0, hours(4)),  # normal
        (50.0, hours(5.5)),  # thick: one to two hours more
        (75.0, hours(3.5)),
        (60.0, hours(4.75)),
    ],
)
def test_checkpoint_table(core, expected):
    assert CHECKPOINT.duration_for_core(core) == expected


def test_checkpoint_extrapolates_and_clamps():
    assert CHECKPOINT.duration_for_core(95.0) == hours(2.5)
    assert CHECKPOINT.duration_for_core(20.0) == hours(6.5)
    assert CHECKPOINT.duration_for_core(85.0) == hours(2.5)


def test_checkpoint_rounds_to_five_minutes():
    assert CHECKPOINT.duration_for_core(69.6).total_seconds() % 300 == 0


def test_estimates_give_planned_durations():
    assert RIBBE.planned_durations("thin") == {"slow": hours(3)}
    assert RIBBE.planned_durations("normal") == {"slow": hours(4)}
    assert RIBBE.planned_durations("thick") == {"slow": hours(5.5)}
    assert RIBBE.planned_durations(None) == {"slow": hours(4)}  # default: normal
    with pytest.raises(KeyError):
        RIBBE.planned_durations("huge")


def test_builtin_recipes_load():
    recipes = load_builtin_recipes()
    assert "nrk_langtidsstekt_ribbe" in recipes


def test_ribbe_oven_steps_match_nrk():
    oven = {p.id: p.oven for p in RIBBE.phases}
    assert (oven["render"].temp, oven["render"].mode) == (170, OvenMode.CONVENTIONAL)
    assert (oven["slow"].temp, oven["slow"].mode) == (90, OvenMode.FAN)
    assert oven["stage3"].temp == 110
    assert oven["stage4"].temp == 150
    assert oven["stage5"].temp == 210
    assert oven["grill"] is None  # keep: the user turns the grill on
    assert oven["rest"].mode == OvenMode.OFF
    assert RIBBE.phase("render").duration == timedelta(minutes=60)
    assert RIBBE.phase("slow").exit_guard.min_core == 83


def test_ribbe_waiting_steps_have_deadlines():
    preheat = RIBBE.phase("preheat")
    assert preheat.starts_cook and preheat.end == EndRule.CONFIRM
    assert preheat.on_deadline == OnDeadline.OVEN_OFF
    grill = RIBBE.phase("grill")
    assert grill.on_deadline == OnDeadline.NEXT
    assert grill.deadline == timedelta(minutes=15)
    assert grill.action.urgent


def test_never_above_max_or_grill():
    for spec in RIBBE.phases:
        if spec.oven is not None and spec.oven.temp is not None:
            assert spec.oven.temp <= MAX_OVEN_TEMP
    assert {m.value for m in OvenMode} == {"conventional", "fan", "off"}


def test_phase_order():
    assert RIBBE.next_phase("render") == "slow"
    assert RIBBE.next_phase("grill") == "rest"
    assert RIBBE.next_phase("rest") == DONE
    assert [p.id for p in RIBBE.before_start_phases] == ["tempering", "preheat"]
    assert RIBBE.first_cook_phase.id == "render"


def test_installation_ceiling_can_only_be_lowered():
    assert clamp_oven_temp(250, Settings()) == 210
    assert clamp_oven_temp(200, Settings(max_oven_temp=180)) == 180
    assert clamp_oven_temp(200, Settings(max_oven_temp=300)) == 200
