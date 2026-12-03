from datetime import timedelta

import pytest

from custom_components.ribbesteker.core.recipe import (
    MAX_OVEN_TEMP,
    PHASES,
    OvenMode,
    PhaseId,
    Settings,
    Thickness,
    next_phase,
    slow_duration_for_core,
    slow_duration_for_thickness,
)

S = Settings()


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
    assert slow_duration_for_core(core, S) == expected


def test_checkpoint_extrapolates_and_clamps():
    assert slow_duration_for_core(95.0, S) == S.slow_min
    assert slow_duration_for_core(20.0, S) == S.slow_max
    # Between the last point and the clamp, the end segment is extended.
    assert slow_duration_for_core(85.0, S) == hours(2.5)


def test_checkpoint_rounds_to_five_minutes():
    assert slow_duration_for_core(69.6, S).total_seconds() % 300 == 0


def test_thickness_guess_matches_table():
    assert slow_duration_for_thickness(Thickness.THIN, S) == hours(3)
    assert slow_duration_for_thickness(Thickness.NORMAL, S) == hours(4)
    assert slow_duration_for_thickness(Thickness.THICK, S) == hours(5.5)


def test_recipe_never_asks_for_more_than_max_or_grill():
    for spec in PHASES:
        if spec.oven_temp is not None:
            assert spec.oven_temp <= MAX_OVEN_TEMP
    assert {m.value for m in OvenMode} == {"conventional", "fan", "off"}


def test_recipe_oven_steps_match_nrk():
    by_id = {s.id: s for s in PHASES}
    assert (by_id[PhaseId.RENDER].oven_temp, by_id[PhaseId.RENDER].oven_mode) == (170, OvenMode.CONVENTIONAL)
    assert (by_id[PhaseId.SLOW].oven_temp, by_id[PhaseId.SLOW].oven_mode) == (90, OvenMode.FAN)
    assert by_id[PhaseId.STAGE3].oven_temp == 110
    assert by_id[PhaseId.STAGE4].oven_temp == 150
    assert by_id[PhaseId.STAGE5].oven_temp == 210
    assert by_id[PhaseId.GRILL].oven_mode is None  # the user turns the grill on
    assert by_id[PhaseId.REST].oven_mode == OvenMode.OFF


def test_phase_order():
    assert next_phase(PhaseId.RENDER) == PhaseId.SLOW
    assert next_phase(PhaseId.GRILL) == PhaseId.REST
    assert next_phase(PhaseId.REST) == PhaseId.DONE
