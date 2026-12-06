"""Whole cooks against the thermal model."""

import json
import math
from datetime import datetime, timedelta, timezone

import pytest

from custom_components.ribbesteker.core.engine import Alert, EventKind
from custom_components.ribbesteker.core.recipe import DONE
from custom_components.ribbesteker.core.recipe_schema import parse_recipe
from custom_components.ribbesteker.core.simulator import SimUser, k_for_checkpoint, simulate
from recipes_for_tests import roast_recipe

T0 = datetime(2026, 12, 24, 10, 0, tzinfo=timezone(timedelta(hours=1)))


def at(hours: float) -> datetime:
    return T0 + timedelta(hours=hours)


@pytest.mark.parametrize(
    "rib, slow_hours, finish_hours",
    [
        ("thin", 3.0, 6.0),
        ("normal", 4.0, 7.0),
        ("thick", 5.5, 8.5),
    ],
)
def test_full_cook_per_thickness(rib, slow_hours, finish_hours):
    # The user guesses "normal"; the checkpoint has to find the real thickness.
    result = simulate(T0, rib=rib, estimate="normal")
    state = result.engine.state
    assert state.phase == DONE
    # Probe noise can move the checkpoint by a rounding step (5 min).
    assert abs(state.durations["slow"] - timedelta(hours=slow_hours)) <= timedelta(minutes=5)
    assert result.finished_at is not None
    # Grill and confirms take a few minutes more or less than the nominal plan.
    assert abs(result.finished_at - at(finish_hours)) <= timedelta(minutes=10)


def test_phase_order_and_oven_commands():
    result = simulate(T0)
    phases = [p for p, _ in result.engine.state.history]
    assert phases == ["render", "slow", "stage3", "stage4", "stage5", "grill", "rest", "done"]
    temps = [o.temp for _, o in result.oven_commands]
    # Start-now: the sim begins with the oven preheated, the engine still sends 170.
    assert temps == [170.0, 90.0, 110.0, 150.0, 210.0, None]
    assert max(t for t in temps if t is not None) <= 210.0


def test_scheduled_start_from_cold_oven():
    result = simulate(at(-1.5), start_time=T0)
    state = result.engine.state
    starts = dict(state.history)
    assert starts["tempering"] == at(-1)
    assert starts["preheat"] == at(-0.25)
    assert starts["render"] == T0
    assert state.phase == DONE
    assert abs(result.finished_at - at(7)) <= timedelta(minutes=10)


def test_very_thick_rib_gets_the_slow_stage_extended():
    k = k_for_checkpoint(42.0)  # thicker than the recipe's thickest example
    result = simulate(T0, food_k=k)
    state = result.engine.state
    assert state.extensions.get("slow", timedelta(0)) > timedelta(0)
    assert any(e.kind == EventKind.PHASE_EXTENDED for e in result.events)
    assert state.phase == DONE


def test_probe_dropout_is_survived():
    dropout = ((at(2), at(2.5)),)
    result = simulate(T0, probe_dropouts=dropout)
    raised = [e.alert for e in result.events if e.kind == EventKind.ALERT]
    cleared = [e.alert for e in result.events if e.kind == EventKind.ALERT_CLEARED]
    assert Alert.PROBE_STALE in raised
    assert Alert.PROBE_STALE in cleared
    assert result.engine.state.phase == DONE


def test_flip_triggers_probe_moved_but_not_a_false_extension():
    result = simulate(T0)
    raised = [e.alert for e in result.events if e.kind == EventKind.ALERT]
    assert Alert.PROBE_MOVED in raised
    assert result.engine.state.extensions.get("slow", timedelta(0)) == timedelta(0)


def test_user_never_confirms_crackling():
    result = simulate(T0, user=SimUser(confirms_grill=False))
    raised = [e.alert for e in result.events if e.kind == EventKind.ALERT]
    assert Alert.DEADLINE_PASSED in raised
    assert result.engine.state.phase == DONE
    assert result.oven_commands[-1][1].temp is None  # oven off


def test_roast_ends_on_core_target():
    recipe = parse_recipe(roast_recipe())
    # A roast that warms 5 → 56 °C in about 90 min at 120 °C.
    k = -math.log((120 - 56) / (120 - 5)) / 90
    result = simulate(
        T0,
        recipe=recipe,
        food_k=k,
        start_core=5.0,
        user=SimUser(grill_phase=None, probe_moved_phase=None),
    )
    state = result.engine.state
    assert state.phase == DONE
    starts = dict(state.history)
    roast_minutes = (starts["rest"] - starts["roast"]).total_seconds() / 60
    assert 88 <= roast_minutes <= 95
    core_at_rest = min(result.trace, key=lambda p: abs(p.at - starts["rest"])).core
    assert core_at_rest == pytest.approx(56.5, abs=1.0)
    assert not any(e.alert == Alert.CORE_TARGET_NOT_REACHED for e in result.events)


# ----- fast and slow probes -----------------------------------------------------------


def probe_rate(seconds: int):
    """Simulation options for a probe that reports every ``seconds``."""
    step = min(seconds, 10)
    return dict(step=timedelta(seconds=step), probe_interval=timedelta(seconds=seconds))


# The flip in a realistic way: the probe is out for 30 s and cools in the air.
REALISTIC_FLIP = SimUser(probe_out_time=timedelta(seconds=30))


@pytest.mark.parametrize(
    "seconds, rib, slow_hours",
    [
        (30, "thin", 3.0),
        (30, "normal", 4.0),
        (30, "thick", 5.5),
        (1, "normal", 4.0),
    ],
)
def test_cook_with_fast_and_slow_probes(seconds, rib, slow_hours):
    result = simulate(T0, rib=rib, user=REALISTIC_FLIP, **probe_rate(seconds))
    state = result.engine.state
    assert state.phase == DONE
    assert abs(state.durations["slow"] - timedelta(hours=slow_hours)) <= timedelta(minutes=5)
    raised = [e.alert for e in result.events if e.kind == EventKind.ALERT]
    # The pulled probe is noticed once, and nothing else goes off.
    assert raised == [Alert.PROBE_MOVED]
    assert state.extensions.get("slow", timedelta(0)) == timedelta(0)


def test_realtime_probe_keeps_the_stored_state_small():
    result = simulate(T0, user=REALISTIC_FLIP, **probe_rate(1))
    size = len(json.dumps(result.engine.to_dict()))
    assert size < 40_000


@pytest.mark.parametrize("seconds", [1, 30])
def test_roast_with_fast_and_slow_probes(seconds):
    recipe = parse_recipe(roast_recipe())
    k = -math.log((120 - 56) / (120 - 5)) / 90
    result = simulate(
        T0,
        recipe=recipe,
        food_k=k,
        start_core=5.0,
        user=SimUser(grill_phase=None, probe_moved_phase=None),
        **probe_rate(seconds),
    )
    starts = dict(result.engine.state.history)
    assert result.engine.state.phase == DONE
    roast_minutes = (starts["rest"] - starts["roast"]).total_seconds() / 60
    assert 88 <= roast_minutes <= 95
