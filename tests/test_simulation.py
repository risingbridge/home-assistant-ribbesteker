"""Whole cooks against the thermal model."""

from datetime import datetime, timedelta, timezone

import pytest

from custom_components.ribbesteker.core.engine import Alert, EventKind
from custom_components.ribbesteker.core.recipe import PhaseId, Thickness
from custom_components.ribbesteker.core.simulator import SimUser, k_for_checkpoint, simulate

T0 = datetime(2026, 12, 24, 10, 0, tzinfo=timezone(timedelta(hours=1)))


def at(hours: float) -> datetime:
    return T0 + timedelta(hours=hours)


@pytest.mark.parametrize(
    "rib, slow_hours, finish_hours",
    [
        (Thickness.THIN, 3.0, 6.0),
        (Thickness.NORMAL, 4.0, 7.0),
        (Thickness.THICK, 5.5, 8.5),
    ],
)
def test_full_cook_per_thickness(rib, slow_hours, finish_hours):
    # The user guesses "normal"; the checkpoint has to find the real thickness.
    result = simulate(T0, thickness=rib, guess=Thickness.NORMAL)
    state = result.engine.state
    assert state.phase == PhaseId.DONE
    # Probe noise can move the checkpoint by a rounding step (5 min).
    assert abs(state.slow_duration - timedelta(hours=slow_hours)) <= timedelta(minutes=5)
    assert result.finished_at is not None
    # Grill and confirms take a few minutes more or less than the nominal plan.
    assert abs(result.finished_at - at(finish_hours)) <= timedelta(minutes=10)


def test_phase_order_and_oven_commands():
    result = simulate(T0)
    phases = [p for p, _ in result.engine.state.history]
    assert phases == [
        PhaseId.RENDER,
        PhaseId.SLOW,
        PhaseId.STAGE3,
        PhaseId.STAGE4,
        PhaseId.STAGE5,
        PhaseId.GRILL,
        PhaseId.REST,
        PhaseId.DONE,
    ]
    temps = [o.temp for _, o in result.oven_commands]
    # Start-now: the sim begins with the oven preheated, the engine still sends 170.
    assert temps == [170.0, 90.0, 110.0, 150.0, 210.0, None]
    assert max(t for t in temps if t is not None) <= 210.0


def test_scheduled_start_from_cold_oven():
    result = simulate(at(-1.5), start_time=T0)
    state = result.engine.state
    starts = dict(state.history)
    assert starts[PhaseId.TEMPERING] == at(-1)
    assert starts[PhaseId.PREHEAT] == at(-0.25)
    assert starts[PhaseId.RENDER] == T0
    assert state.phase == PhaseId.DONE
    assert abs(result.finished_at - at(7)) <= timedelta(minutes=10)


def test_very_thick_rib_gets_the_slow_stage_extended():
    k = k_for_checkpoint(42.0)  # thicker than the recipe's thickest example
    result = simulate(T0, rib_k=k)
    state = result.engine.state
    assert state.slow_extended_by > timedelta(0)
    assert any(e.kind == EventKind.PHASE_EXTENDED for e in result.events)
    assert state.phase == PhaseId.DONE


def test_probe_dropout_is_survived():
    dropout = ((at(2), at(2.5)),)
    result = simulate(T0, probe_dropouts=dropout)
    raised = [e.alert for e in result.events if e.kind == EventKind.ALERT]
    cleared = [e.alert for e in result.events if e.kind == EventKind.ALERT_CLEARED]
    assert Alert.PROBE_STALE in raised
    assert Alert.PROBE_STALE in cleared
    assert result.engine.state.phase == PhaseId.DONE


def test_flip_triggers_probe_moved_but_not_a_false_extension():
    result = simulate(T0)
    raised = [e.alert for e in result.events if e.kind == EventKind.ALERT]
    assert Alert.PROBE_MOVED in raised
    assert result.engine.state.slow_extended_by == timedelta(0)


def test_user_never_confirms_crackling():
    result = simulate(T0, user=SimUser(confirms_grill=False))
    raised = [e.alert for e in result.events if e.kind == EventKind.ALERT]
    assert Alert.GRILL_TIMEOUT in raised
    assert result.engine.state.phase == PhaseId.DONE
    assert result.oven_commands[-1][1].temp is None  # oven off
