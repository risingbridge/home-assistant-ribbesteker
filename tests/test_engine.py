from datetime import datetime, timedelta, timezone

import pytest

from custom_components.ribbesteker.core.engine import (
    Alert,
    CookError,
    Engine,
    Event,
    EventKind,
    SetOven,
)
from custom_components.ribbesteker.core.recipe import (
    Action,
    OvenMode,
    PhaseId,
    Settings,
    Thickness,
)

T0 = datetime(2026, 12, 24, 10, 0, tzinfo=timezone(timedelta(hours=1)))


def m(minutes: float) -> datetime:
    return T0 + timedelta(minutes=minutes)


def ovens(outputs):
    return [o for o in outputs if isinstance(o, SetOven)]


def events(outputs, kind=None):
    return [o for o in outputs if isinstance(o, Event) and (kind is None or o.kind == kind)]


def alerts(outputs):
    return [e.alert for e in events(outputs, EventKind.ALERT)]


def started(settings=None, core=10.0, thickness=Thickness.NORMAL):
    """An engine with the rib in the oven at T0."""
    engine = Engine(settings)
    engine.update_probe(T0, core)
    engine.start(T0, thickness=thickness)
    return engine


def run_to(engine, minute, core):
    """Feed one probe reading per minute (constant core) up to ``minute``."""
    start = int((engine.tracker.last_reading.at - T0).total_seconds() // 60) + 1
    out = []
    for i in range(start, int(minute) + 1):
        out += engine.update_probe(m(i), core)
    return out


# ----- start ---------------------------------------------------------------


def test_start_now_goes_to_stage_one():
    engine = Engine()
    engine.update_probe(T0, 10.0)
    out = engine.start(T0)
    assert engine.state.phase == PhaseId.RENDER
    assert ovens(out) == [SetOven(170.0, OvenMode.CONVENTIONAL)]
    assert engine.state.phase_ends_at == m(60)
    assert engine.next_wakeup() <= m(60)


def test_cannot_start_twice():
    engine = started()
    with pytest.raises(CookError):
        engine.start(m(1))


def test_scheduled_start_reminders_and_preheat():
    engine = Engine()
    engine.update_probe(m(-90), 6.0)
    out = engine.start(m(-90), start_time=T0)  # 08:30, start at 10:00
    assert engine.state.phase == PhaseId.PLANNED
    assert ovens(out) == []
    assert engine.next_wakeup() == m(-60)

    out = engine.tick(m(-60))
    assert engine.state.phase == PhaseId.TEMPERING
    assert [e.action for e in events(out, EventKind.ACTION_REQUIRED)] == [Action.TAKE_OUT_OF_FRIDGE]
    assert ovens(out) == []

    out = engine.tick(m(-15))
    assert engine.state.phase == PhaseId.PREHEAT
    assert ovens(out) == [SetOven(170.0, OvenMode.CONVENTIONAL)]
    assert [e.action for e in events(out, EventKind.ACTION_REQUIRED)] == [Action.SCALD_AND_PUT_IN]

    # Nothing happens on its own: the rib goes in when the user confirms.
    out = engine.tick(m(0))
    assert engine.state.phase == PhaseId.PREHEAT
    assert events(out, EventKind.REMINDER)

    out = engine.confirm(m(3))
    assert engine.state.phase == PhaseId.RENDER
    assert engine.state.start_time == m(3)
    assert engine.state.phase_ends_at == m(63)
    assert ovens(out) == []  # already at 170 °C


def test_scheduled_start_close_by_skips_to_preheat_without_stale_actions():
    engine = Engine()
    out = engine.start(m(-10), start_time=T0)
    assert engine.state.phase == PhaseId.PREHEAT
    assert [e.action for e in events(out, EventKind.ACTION_REQUIRED)] == [Action.SCALD_AND_PUT_IN]
    assert ovens(out) == [SetOven(170.0, OvenMode.CONVENTIONAL)]
    # Phases are not entered before the cook was started.
    assert all(at >= m(-10) for _, at in engine.state.history)


def test_start_time_in_the_past_means_now():
    engine = Engine()
    engine.start(m(5), start_time=T0)
    assert engine.state.phase == PhaseId.RENDER
    assert engine.state.start_time == m(5)


# ----- checkpoint ----------------------------------------------------------


@pytest.mark.parametrize(
    "core, slow_hours",
    [(80.0, 3.0), (70.0, 4.0), (50.0, 5.5)],
)
def test_checkpoint_sets_slow_stage(core, slow_hours):
    engine = started()
    out = run_to(engine, 60, core)
    assert engine.state.phase == PhaseId.SLOW
    assert engine.state.checkpoint_core == core
    assert engine.state.slow_duration == timedelta(hours=slow_hours)
    assert engine.state.phase_ends_at == m(60) + timedelta(hours=slow_hours)
    assert ovens(out) == [SetOven(90.0, OvenMode.FAN)]
    [checkpoint] = events(out, EventKind.CHECKPOINT)
    assert checkpoint.data["slow_minutes"] == slow_hours * 60
    assert [e.action for e in events(out, EventKind.ACTION_REQUIRED)] == [Action.FLIP_AND_BRIDGE]


def test_checkpoint_without_probe_uses_thickness_guess():
    engine = started(thickness=Thickness.THICK)
    out = engine.tick(m(60))
    assert engine.state.phase == PhaseId.SLOW
    assert engine.state.checkpoint_core is None
    assert engine.state.slow_duration == timedelta(hours=5.5)
    assert Alert.CHECKPOINT_NO_PROBE in alerts(out)


def test_predicted_finish_for_the_reference_rib():
    engine = started()
    snap = engine.snapshot(m(1))
    # 10:00 in, 17:00 served, as in the recipe.
    assert snap.predicted_finish == m(7 * 60)
    run_to(engine, 60, 80.0)  # thin rib: one hour less
    assert engine.snapshot(m(60)).predicted_finish == m(6 * 60)


# ----- slow stage guard -----------------------------------------------------


def test_slow_stage_is_extended_while_core_is_behind():
    engine = started()
    run_to(engine, 60, 70.0)
    end = engine.state.phase_ends_at
    minutes = int((end - T0).total_seconds() // 60)
    out = run_to(engine, minutes, 80.0)
    assert engine.state.phase == PhaseId.SLOW
    assert engine.state.slow_extended_by == timedelta(minutes=15)
    assert engine.state.phase_ends_at == end + timedelta(minutes=15)
    assert Alert.CORE_BEHIND in alerts(out)
    assert ovens(out) == []

    out = run_to(engine, minutes + 15, 84.0)
    assert engine.state.phase == PhaseId.STAGE3
    assert ovens(out) == [SetOven(110.0, OvenMode.FAN)]
    assert Alert.CORE_BEHIND in [e.alert for e in events(out, EventKind.ALERT_CLEARED)]


def test_slow_stage_extension_has_a_maximum():
    engine = started()
    run_to(engine, 60, 70.0)
    end_minutes = int((engine.state.phase_ends_at - T0).total_seconds() // 60)
    run_to(engine, end_minutes + 200, 75.0)
    assert engine.state.phase != PhaseId.SLOW
    assert engine.state.slow_extended_by == Settings().slow_extension_max


def test_slow_stage_moves_on_without_probe():
    engine = started()
    run_to(engine, 60, 70.0)
    engine.tick(m(60 + 240))
    assert engine.state.phase == PhaseId.STAGE3


# ----- actions and reminders -------------------------------------------------


def test_reminders_until_confirmed():
    engine = started()
    run_to(engine, 60, 70.0)
    out = run_to(engine, 66, 71.0)
    assert [e.action for e in events(out, EventKind.REMINDER)] == [Action.FLIP_AND_BRIDGE]
    engine.confirm(m(67))
    out = run_to(engine, 80, 72.0)
    assert events(out, EventKind.REMINDER) == []
    assert engine.state.pending_action is None


def test_wait_for_confirm_holds_the_oven_change():
    engine = started(Settings(wait_for_confirm=True))
    out = run_to(engine, 60, 70.0)
    assert engine.state.phase == PhaseId.SLOW
    assert engine.state.awaiting_confirm
    assert ovens(out) == []
    assert engine.state.phase_ends_at is None

    out = engine.confirm(m(70))
    assert ovens(out) == [SetOven(90.0, OvenMode.FAN)]
    assert engine.state.phase_ends_at == m(70) + timedelta(hours=4)


# ----- top end: 210 °C and the grill ----------------------------------------


def to_stage(engine, phase, core=95.0):
    """Skip forward until ``phase`` is the current phase."""
    t = engine.tracker.last_reading.at
    while engine.state.phase != phase:
        t += timedelta(seconds=1)
        engine.update_probe(t, core)
        engine.skip(t)
    return t


def test_low_core_before_high_heat_warns():
    engine = started()
    t = to_stage(engine, PhaseId.STAGE4, core=85.0)
    out = []
    end = engine.state.phase_ends_at
    while t < end:
        t += timedelta(minutes=1)
        out += engine.update_probe(t, 85.0)
    assert engine.state.phase == PhaseId.STAGE5
    assert Alert.CORE_LOW_BEFORE_HIGH_HEAT in alerts(out)
    assert ovens(out) == [SetOven(210.0, OvenMode.FAN)]


def test_grill_is_never_commanded_and_confirm_turns_the_oven_off():
    engine = started()
    t = to_stage(engine, PhaseId.STAGE5)
    end = engine.state.phase_ends_at
    out = engine.update_probe(end, 97.0)
    assert engine.state.phase == PhaseId.GRILL
    assert ovens(out) == []  # stays at 210, the user turns on the grill
    assert [e.action for e in events(out, EventKind.ACTION_REQUIRED)] == [Action.TURN_ON_GRILL]

    out = engine.confirm(end + timedelta(minutes=5))
    assert engine.state.phase == PhaseId.REST
    assert ovens(out) == [SetOven(None, OvenMode.OFF)]

    out = engine.tick(end + timedelta(minutes=15))
    assert engine.state.phase == PhaseId.DONE
    assert events(out, EventKind.FINISHED)
    assert engine.next_wakeup() is None


def test_grill_timeout_turns_the_oven_off():
    engine = started()
    to_stage(engine, PhaseId.GRILL)
    grill_start = engine.state.phase_started_at
    out = engine.tick(grill_start + timedelta(minutes=8))
    assert len(events(out, EventKind.REMINDER)) == 1  # only one even after a gap
    out = engine.tick(grill_start + timedelta(minutes=15))
    assert engine.state.phase == PhaseId.REST
    assert Alert.GRILL_TIMEOUT in alerts(out)
    assert ovens(out) == [SetOven(None, OvenMode.OFF)]


def test_oven_never_above_max_in_any_command():
    engine = started()
    seen = []
    t = T0
    while engine.is_active:
        t += timedelta(minutes=1)
        seen += ovens(engine.update_probe(t, 95.0))
        if engine.state.pending_action is not None:
            seen += ovens(engine.confirm(t))
    assert seen
    assert max(o.temp or 0 for o in seen) <= 210.0
    assert all(o.mode in (OvenMode.CONVENTIONAL, OvenMode.FAN, OvenMode.OFF) for o in seen)


# ----- probe alerts -------------------------------------------------------


def test_probe_stale_alert_raised_and_cleared():
    engine = started()
    out = engine.tick(m(6))
    assert Alert.PROBE_STALE in alerts(out)
    assert Alert.PROBE_STALE in engine.snapshot(m(6)).alerts
    out = engine.update_probe(m(7), 30.0)
    assert Alert.PROBE_STALE in [e.alert for e in events(out, EventKind.ALERT_CLEARED)]


def test_probe_moved_alert():
    engine = started()
    run_to(engine, 70, 72.0)
    out = engine.update_probe(m(71), 55.0)
    assert Alert.PROBE_MOVED in alerts(out)


def test_probe_implausible():
    engine = started()
    out = engine.update_probe(m(1), 120.0)
    assert Alert.PROBE_IMPLAUSIBLE in alerts(out)


# ----- control commands -----------------------------------------------------


def test_abort_turns_the_oven_off():
    engine = started()
    out = engine.abort(m(10))
    assert engine.state.phase == PhaseId.ABORTED
    assert ovens(out) == [SetOven(None, OvenMode.OFF)]
    assert engine.next_wakeup() is None
    assert engine.abort(m(11)) == []


def test_abort_before_oven_was_used_sends_nothing():
    engine = Engine()
    engine.start(m(-120), start_time=T0)
    out = engine.abort(m(-100))
    assert ovens(out) == []


def test_extend_current_phase():
    engine = started()
    engine.extend(m(10), 20)
    assert engine.state.phase_ends_at == m(80)
    assert engine.snapshot(m(10)).predicted_finish == m(7 * 60 + 20)


def test_extend_without_timer_fails():
    engine = Engine()
    engine.start(m(-10), start_time=T0)  # PREHEAT waits for a confirm
    with pytest.raises(CookError):
        engine.extend(m(-9), 10)


# ----- restart --------------------------------------------------------------


def test_restore_resumes_without_repeating_the_oven_command():
    engine = started()
    run_to(engine, 90, 72.0)
    data = engine.to_dict()

    restored = Engine.from_dict(data)
    assert restored.state == engine.state
    out = restored.update_probe(m(91), 72.5)
    assert ovens(out) == []
    assert restored.current_oven_command() == SetOven(90.0, OvenMode.FAN)


def test_restore_after_long_outage_catches_up():
    engine = started()
    run_to(engine, 90, 72.0)
    engine.confirm(m(90))
    restored = Engine.from_dict(engine.to_dict())

    # HA was down from 11:30 until 16:10.
    out = restored.update_probe(m(6 * 60 + 10), 96.0)
    assert restored.state.phase == PhaseId.STAGE4
    # One oven command for the phase we are in, not one per missed phase.
    assert ovens(out) == [SetOven(150.0, OvenMode.FAN)]
    # No action for the missed vegetable step.
    assert events(out, EventKind.ACTION_REQUIRED) == []
    entered = [e.phase for e in events(out, EventKind.PHASE_ENTERED)]
    assert entered == [PhaseId.STAGE3, PhaseId.STAGE4]


def test_restore_rejects_unknown_version():
    with pytest.raises(CookError):
        Engine.from_dict({"version": 99})


# ----- snapshot -------------------------------------------------------------


def test_snapshot_values():
    engine = started()
    run_to(engine, 30, 40.0)
    snap = engine.snapshot(m(30))
    assert snap.phase == PhaseId.RENDER
    assert snap.next_phase == PhaseId.SLOW
    assert snap.next_phase_at == m(60)
    assert snap.oven == SetOven(170.0, OvenMode.CONVENTIONAL)
    assert snap.core == 40.0
    # Halfway between 10 °C at the start and 70 °C at the checkpoint.
    assert snap.expected_core == pytest.approx(40.0)
    phases = [e.phase for e in snap.timeline]
    assert phases == [
        PhaseId.RENDER,
        PhaseId.SLOW,
        PhaseId.STAGE3,
        PhaseId.STAGE4,
        PhaseId.STAGE5,
        PhaseId.GRILL,
        PhaseId.REST,
    ]
    assert snap.timeline[0].status == "current"


def test_expected_curve_uses_the_measured_checkpoint():
    engine = started()
    run_to(engine, 60, 80.0)
    curve = engine.expected_curve(m(60))
    assert curve[0] == (T0, 10.0)
    assert curve[1] == (m(60), 80.0)
    assert curve[2][1] == 85.0
