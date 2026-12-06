from datetime import datetime, timedelta, timezone

import pytest

from custom_components.ribbesteker.core.builtin import nrk_ribbe
from custom_components.ribbesteker.core.engine import (
    Alert,
    CookError,
    Engine,
    Event,
    EventKind,
    SetOven,
    Status,
)
from custom_components.ribbesteker.core.recipe import OvenMode, Settings
from custom_components.ribbesteker.core.recipe_schema import parse_recipe
from recipes_for_tests import roast_recipe

T0 = datetime(2026, 12, 24, 10, 0, tzinfo=timezone(timedelta(hours=1)))
RIBBE = nrk_ribbe()
ROAST = parse_recipe(roast_recipe())


def m(minutes: float) -> datetime:
    return T0 + timedelta(minutes=minutes)


def ovens(outputs):
    return [o for o in outputs if isinstance(o, SetOven)]


def events(outputs, kind=None):
    return [o for o in outputs if isinstance(o, Event) and (kind is None or o.kind == kind)]


def alerts(outputs):
    return [e.alert for e in events(outputs, EventKind.ALERT)]


def required(outputs):
    """The phases that asked for an action."""
    return [e.phase for e in events(outputs, EventKind.ACTION_REQUIRED)]


def started(settings=None, core=10.0, estimate=None, recipe=RIBBE):
    """An engine with the food in the oven at T0."""
    engine = Engine(settings)
    engine.update_probe(T0, core)
    engine.start(T0, recipe, estimate=estimate)
    return engine


def run_to(engine, minute, core):
    """Feed one probe reading per minute (constant core) up to ``minute``."""
    start = int((engine.tracker.last_reading.at - T0).total_seconds() // 60) + 1
    out = []
    for i in range(start, int(minute) + 1):
        out += engine.update_probe(m(i), core)
    return out


# ----- start ---------------------------------------------------------------


def test_start_now_goes_to_first_cook_phase():
    engine = Engine()
    engine.update_probe(T0, 10.0)
    out = engine.start(T0, RIBBE)
    assert engine.state.phase == "render"
    assert ovens(out) == [SetOven(170.0, OvenMode.CONVENTIONAL)]
    assert engine.state.phase_ends_at == m(60)
    assert engine.next_wakeup(T0) <= m(60)
    assert engine.state.estimate == "normal"


def test_cannot_start_twice():
    engine = started()
    with pytest.raises(CookError):
        engine.start(m(1), RIBBE)


def test_unknown_estimate():
    with pytest.raises(CookError):
        Engine().start(T0, RIBBE, estimate="huge")


def test_scheduled_start_reminders_and_preheat():
    engine = Engine()
    engine.update_probe(m(-90), 6.0)
    out = engine.start(m(-90), RIBBE, start_time=T0)  # 08:30, start at 10:00
    assert engine.state.phase == "planned"
    assert ovens(out) == []
    assert engine.next_wakeup(m(-90)) == m(-60)

    out = engine.tick(m(-60))
    assert engine.state.phase == "tempering"
    assert required(out) == ["tempering"]
    assert ovens(out) == []

    out = engine.tick(m(-15))
    assert engine.state.phase == "preheat"
    assert ovens(out) == [SetOven(170.0, OvenMode.CONVENTIONAL)]
    assert required(out) == ["preheat"]

    # Nothing happens on its own: the rib goes in when the user confirms.
    out = engine.tick(m(0))
    assert engine.state.phase == "preheat"
    assert events(out, EventKind.REMINDER)

    out = engine.confirm(m(3))
    assert engine.state.phase == "render"
    assert engine.state.start_time == m(3)
    assert engine.state.phase_ends_at == m(63)
    assert ovens(out) == []  # already at 170 °C


def test_scheduled_start_close_by_skips_to_preheat_without_stale_actions():
    engine = Engine()
    out = engine.start(m(-10), RIBBE, start_time=T0)
    assert engine.state.phase == "preheat"
    assert required(out) == ["preheat"]
    assert ovens(out) == [SetOven(170.0, OvenMode.CONVENTIONAL)]
    # Phases are not entered before the cook was started.
    assert all(at >= m(-10) for _, at in engine.state.history)


def test_start_time_in_the_past_means_now():
    engine = Engine()
    engine.start(m(5), RIBBE, start_time=T0)
    assert engine.state.phase == "render"
    assert engine.state.start_time == m(5)


def test_preheat_deadline_turns_the_oven_off_and_keeps_waiting():
    engine = Engine()
    engine.start(m(-20), RIBBE, start_time=T0)
    engine.tick(m(-15))  # preheat starts; deadline is 75 min later
    out = engine.tick(m(60))
    assert engine.state.phase == "preheat"
    assert Alert.DEADLINE_PASSED in alerts(out)
    assert ovens(out) == [SetOven(None, OvenMode.OFF)]
    # Still waiting; a late confirm starts the cook and heats the oven again.
    out = engine.confirm(m(70))
    assert engine.state.phase == "render"
    assert ovens(out) == [SetOven(170.0, OvenMode.CONVENTIONAL)]


# ----- checkpoint ----------------------------------------------------------


@pytest.mark.parametrize(
    "core, slow_hours",
    [(80.0, 3.0), (70.0, 4.0), (50.0, 5.5)],
)
def test_checkpoint_sets_slow_stage(core, slow_hours):
    engine = started()
    out = run_to(engine, 60, core)
    assert engine.state.phase == "slow"
    assert engine.state.checkpoint_core == core
    assert engine.state.durations["slow"] == timedelta(hours=slow_hours)
    assert engine.state.phase_ends_at == m(60) + timedelta(hours=slow_hours)
    assert ovens(out) == [SetOven(90.0, OvenMode.FAN)]
    [checkpoint] = events(out, EventKind.CHECKPOINT)
    assert checkpoint.data["minutes"] == slow_hours * 60
    assert checkpoint.data["sets_duration_of"] == "slow"
    assert required(out) == ["slow"]
    [action] = events(out, EventKind.ACTION_REQUIRED)
    assert action.action == RIBBE.phase("slow").action.text


def test_checkpoint_without_probe_uses_estimate():
    engine = started(estimate="thick")
    out = engine.tick(m(60))
    assert engine.state.phase == "slow"
    assert engine.state.checkpoint_core is None
    assert engine.state.durations["slow"] == timedelta(hours=5.5)
    assert Alert.CHECKPOINT_NO_PROBE in alerts(out)


def test_predicted_finish_for_the_reference_rib():
    engine = started()
    snap = engine.snapshot(m(1))
    # 10:00 in, 17:00 served, as in the recipe.
    assert snap.predicted_finish == m(7 * 60)
    run_to(engine, 60, 80.0)  # thin rib: one hour less
    assert engine.snapshot(m(60)).predicted_finish == m(6 * 60)


# ----- exit guard -----------------------------------------------------------


def test_slow_stage_is_extended_while_core_is_behind():
    engine = started()
    run_to(engine, 60, 70.0)
    end = engine.state.phase_ends_at
    minutes = int((end - T0).total_seconds() // 60)
    out = run_to(engine, minutes, 80.0)
    assert engine.state.phase == "slow"
    assert engine.state.extensions["slow"] == timedelta(minutes=15)
    assert engine.state.phase_ends_at == end + timedelta(minutes=15)
    assert Alert.CORE_BEHIND in alerts(out)
    assert ovens(out) == []

    out = run_to(engine, minutes + 15, 84.0)
    assert engine.state.phase == "stage3"
    assert ovens(out) == [SetOven(110.0, OvenMode.FAN)]
    assert Alert.CORE_BEHIND in [e.alert for e in events(out, EventKind.ALERT_CLEARED)]


def test_slow_stage_extension_has_a_maximum():
    engine = started()
    run_to(engine, 60, 70.0)
    end_minutes = int((engine.state.phase_ends_at - T0).total_seconds() // 60)
    run_to(engine, end_minutes + 200, 75.0)
    assert engine.state.phase != "slow"
    assert engine.state.extensions["slow"] == RIBBE.phase("slow").exit_guard.max_extension


def test_slow_stage_moves_on_without_probe():
    engine = started()
    run_to(engine, 60, 70.0)
    engine.tick(m(60 + 240))
    assert engine.state.phase == "stage3"


# ----- actions and reminders -------------------------------------------------


def test_reminders_until_confirmed():
    engine = started()
    run_to(engine, 60, 70.0)
    out = run_to(engine, 66, 71.0)
    assert [e.phase for e in events(out, EventKind.REMINDER)] == ["slow"]
    engine.confirm(m(67))
    out = run_to(engine, 80, 72.0)
    assert events(out, EventKind.REMINDER) == []
    assert not engine.state.action_pending


def test_wait_for_confirm_holds_the_oven_change():
    engine = started(Settings(wait_for_confirm=True))
    out = run_to(engine, 60, 70.0)
    assert engine.state.phase == "slow"
    assert engine.state.awaiting_confirm
    assert ovens(out) == []
    assert engine.state.phase_ends_at is None

    out = engine.confirm(m(70))
    assert ovens(out) == [SetOven(90.0, OvenMode.FAN)]
    assert engine.state.phase_ends_at == m(70) + timedelta(hours=4)


def test_wait_for_confirm_never_holds_back_oven_off():
    engine = started(Settings(wait_for_confirm=True))
    t = to_phase(engine, "rest")
    assert not engine.state.awaiting_confirm
    assert engine.current_oven_command() == SetOven(None, OvenMode.OFF)
    assert t is not None


# ----- top end: 210 °C and the grill ----------------------------------------


def to_phase(engine, phase, core=95.0):
    """Skip forward until ``phase`` is the current phase."""
    t = engine.tracker.last_reading.at
    while engine.state.phase != phase:
        t += timedelta(seconds=1)
        engine.update_probe(t, core)
        if engine.state.awaiting_confirm:
            engine.confirm(t)
        engine.skip(t)
    return t


def test_low_core_at_exit_warns():
    engine = started()
    t = to_phase(engine, "stage4", core=85.0)
    out = []
    end = engine.state.phase_ends_at
    while t < end:
        t += timedelta(minutes=1)
        out += engine.update_probe(t, 85.0)
    assert engine.state.phase == "stage5"
    assert Alert.CORE_LOW_AT_EXIT in alerts(out)
    assert ovens(out) == [SetOven(210.0, OvenMode.FAN)]


def test_grill_is_never_commanded_and_confirm_turns_the_oven_off():
    engine = started()
    to_phase(engine, "stage5")
    end = engine.state.phase_ends_at
    out = engine.update_probe(end, 97.0)
    assert engine.state.phase == "grill"
    assert ovens(out) == []  # stays at 210, the user turns on the grill
    assert required(out) == ["grill"]

    out = engine.confirm(end + timedelta(minutes=5))
    assert engine.state.phase == "rest"
    assert ovens(out) == [SetOven(None, OvenMode.OFF)]

    engine.confirm(end + timedelta(minutes=6))  # took it out
    out = engine.tick(end + timedelta(minutes=15))
    assert engine.state.phase == "done"
    assert events(out, EventKind.FINISHED)
    assert engine.next_wakeup(end + timedelta(minutes=15)) is None


def test_grill_deadline_turns_the_oven_off():
    engine = started()
    to_phase(engine, "grill")
    grill_start = engine.state.phase_started_at
    out = engine.tick(grill_start + timedelta(minutes=8))
    assert len(events(out, EventKind.REMINDER)) == 1  # only one even after a gap
    out = engine.tick(grill_start + timedelta(minutes=15))
    assert engine.state.phase == "rest"
    assert Alert.DEADLINE_PASSED in alerts(out)
    assert ovens(out) == [SetOven(None, OvenMode.OFF)]


def test_oven_never_above_max_in_any_command():
    engine = started()
    seen = []
    t = T0
    while engine.is_active:
        t += timedelta(minutes=1)
        seen += ovens(engine.update_probe(t, 95.0))
        if engine.state.action_pending:
            seen += ovens(engine.confirm(t))
    assert seen
    assert max(o.temp or 0 for o in seen) <= 210.0
    assert all(o.mode in (OvenMode.CONVENTIONAL, OvenMode.FAN, OvenMode.OFF) for o in seen)


def test_installation_ceiling_lowers_commands():
    engine = Engine(Settings(max_oven_temp=160))
    engine.update_probe(T0, 10.0)
    out = engine.start(T0, RIBBE)
    assert ovens(out) == [SetOven(160.0, OvenMode.CONVENTIONAL)]


# ----- probe alerts -------------------------------------------------------


def test_probe_stale_alert_raised_and_cleared():
    engine = started()
    out = engine.tick(m(6))
    assert Alert.PROBE_STALE in alerts(out)
    assert Alert.PROBE_STALE in engine.snapshot(m(6)).alerts
    out = engine.update_probe(m(7), 30.0)
    assert Alert.PROBE_STALE in [e.alert for e in events(out, EventKind.ALERT_CLEARED)]


def test_next_wakeup_is_never_in_the_past_while_the_probe_is_stale():
    # A wakeup in the past makes the caller wake at once, and again after that tick.
    engine = started()
    assert engine.next_wakeup(m(1)) == m(5) + timedelta(seconds=1)  # when it goes stale
    engine.tick(m(20))
    assert engine.snapshot(m(20)).alerts == {Alert.PROBE_STALE}
    assert engine.next_wakeup(m(20)) == m(60)  # the phase end, not the stale time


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
    assert engine.state.phase == "aborted"
    assert ovens(out) == [SetOven(None, OvenMode.OFF)]
    assert engine.next_wakeup(m(10)) is None
    assert engine.abort(m(11)) == []


def test_abort_before_oven_was_used_sends_nothing():
    engine = Engine()
    engine.start(m(-120), RIBBE, start_time=T0)
    out = engine.abort(m(-100))
    assert ovens(out) == []


def test_reset_returns_to_idle():
    engine = started()
    with pytest.raises(CookError):
        engine.reset(m(1))
    engine.abort(m(2))
    engine.reset(m(3))
    assert engine.state.phase == "idle"
    assert engine.recipe is None
    assert engine.status() == (Status.IDLE, False)
    engine.start(m(4), RIBBE)  # can start again
    assert engine.state.phase == "render"


def test_extend_current_phase():
    engine = started()
    engine.extend(m(10), 20)
    assert engine.state.phase_ends_at == m(80)
    assert engine.snapshot(m(10)).predicted_finish == m(7 * 60 + 20)


def test_extend_without_timer_fails():
    engine = Engine()
    engine.start(m(-10), RIBBE, start_time=T0)  # preheat waits for a confirm
    with pytest.raises(CookError):
        engine.extend(m(-9), 10)


def test_extend_refused_after_a_due_phase_end_keeps_its_outputs():
    # "+5 min" pressed just as the 210 °C stage ends, before the tick: the engine
    # first moves on to the grill step, which has no timer, and then refuses.
    engine = started()
    while engine.state.phase != "stage5":
        engine.skip(T0)
    late = engine.state.phase_ends_at + timedelta(seconds=2)
    engine.update_probe(late - timedelta(seconds=30), 95.0)
    with pytest.raises(CookError) as caught:
        engine.extend(late, 5)
    assert engine.state.phase == "grill"
    # The grill step's notification is not lost with the error.
    assert required(caught.value.outputs) == ["grill"]
    assert "grill" in [e.phase for e in events(caught.value.outputs, EventKind.PHASE_ENTERED)]


# ----- status for automations ------------------------------------------------


def test_status_through_a_cook():
    engine = Engine()
    assert engine.status() == (Status.IDLE, False)
    engine.update_probe(m(-90), 6.0)
    engine.start(m(-90), RIBBE, start_time=T0)
    assert engine.status() == (Status.SCHEDULED, False)
    engine.tick(m(-60))
    assert engine.status() == (Status.ATTENTION, False)  # take the rib out
    engine.confirm(m(-59))
    assert engine.status() == (Status.PREPARING, False)
    engine.update_probe(m(-1), 10.0)
    engine.confirm(m(0))  # rib in
    run_to(engine, 30, 40.0)
    assert engine.status() == (Status.COOKING, False)
    run_to(engine, 60, 70.0)
    assert engine.status() == (Status.ATTENTION, False)  # flip
    # A probe problem beats the waiting action.
    engine.tick(m(67))
    assert engine.status() == (Status.PROBLEM, False)


def test_status_urgent_resting_done_aborted():
    engine = started()
    to_phase(engine, "grill")
    assert engine.status() == (Status.ATTENTION, True)
    t = engine.state.phase_started_at + timedelta(minutes=5)
    engine.confirm(t)
    assert engine.state.phase == "rest"
    assert engine.status() == (Status.ATTENTION, False)  # take it out
    engine.confirm(t)
    assert engine.status() == (Status.RESTING, False)
    engine.tick(t + timedelta(minutes=10))
    assert engine.status() == (Status.DONE, False)
    snap = engine.snapshot(t + timedelta(minutes=10))
    assert snap.status == Status.DONE

    engine = started()
    engine.abort(m(1))
    assert engine.status() == (Status.ABORTED, False)


# ----- core-ended phases ------------------------------------------------------


def roast_started(core=5.0):
    return started(recipe=ROAST, core=core)


def test_core_phase_ends_when_target_is_held():
    engine = roast_started()
    assert engine.state.phase == "roast"
    assert engine.state.phase_max_at == m(180)
    run_to(engine, 40, 50.0)
    out = engine.update_probe(m(41), 56.2)
    assert engine.state.phase == "roast"  # one reading is not enough
    out = engine.update_probe(m(42), 56.4)
    assert engine.state.phase == "rest"
    assert [e.phase for e in events(out, EventKind.PHASE_ENTERED)] == ["rest"]
    assert ovens(out) == [SetOven(None, OvenMode.OFF)]
    assert engine.state.history[-1] == ("rest", m(42))


def test_core_phase_ignores_a_single_spike():
    engine = roast_started()
    run_to(engine, 40, 50.0)
    engine.update_probe(m(41), 57.0)
    engine.update_probe(m(42), 50.0)
    engine.update_probe(m(43), 57.0)
    assert engine.state.phase == "roast"


def test_core_phase_respects_min_time():
    engine = roast_started(core=50.0)
    run_to(engine, 10, 57.0)  # at target long before the 30 min minimum
    assert engine.state.phase == "roast"
    assert engine.next_wakeup(m(10)) <= m(30)
    engine.tick(m(30))
    assert engine.state.phase == "rest"
    assert engine.state.history[-1] == ("rest", m(30))


def test_next_wakeup_skips_a_passed_core_minimum():
    engine = roast_started()
    run_to(engine, 40, 50.0)  # past the 30 min minimum, below the target
    assert engine.state.phase == "roast"
    wakeup = engine.next_wakeup(m(40))
    assert wakeup is not None and wakeup > m(40)


def test_core_phase_max_time_alerts_and_moves_on():
    engine = roast_started()
    out = run_to(engine, 180, 40.0)
    assert engine.state.phase == "rest"
    assert Alert.CORE_TARGET_NOT_REACHED in alerts(out)


def test_core_phase_waits_during_probe_dropout():
    engine = roast_started()
    run_to(engine, 40, 50.0)
    engine.tick(m(100))  # probe gone for an hour
    assert engine.state.phase == "roast"
    assert engine.status()[0] == Status.PROBLEM


def test_core_phase_can_be_extended():
    engine = roast_started()
    engine.extend(m(10), 30)
    assert engine.state.phase_max_at == m(210)


def test_core_phase_prediction_follows_the_eta():
    engine = roast_started()
    nominal_finish = engine.snapshot(m(0)).predicted_finish
    assert nominal_finish == m(90 + 15)
    # Rising 1 °C per minute from 20 °C: about 36 min to 56 °C.
    for i in range(1, 21):
        engine.update_probe(m(i), 20.0 + i)
    snap = engine.snapshot(m(20))
    assert snap.predicted_finish < nominal_finish
    assert snap.next_phase_at >= m(30)  # never before the minimum


# ----- restart --------------------------------------------------------------


def test_restore_resumes_without_repeating_the_oven_command():
    engine = started()
    run_to(engine, 90, 72.0)
    data = engine.to_dict()

    restored = Engine.from_dict(data)
    assert restored.state == engine.state
    assert restored.recipe == RIBBE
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
    assert restored.state.phase == "stage4"
    # One oven command for the phase we are in, not one per missed phase.
    assert ovens(out) == [SetOven(150.0, OvenMode.FAN)]
    # No action for the missed vegetable step.
    assert events(out, EventKind.ACTION_REQUIRED) == []
    entered = [e.phase for e in events(out, EventKind.PHASE_ENTERED)]
    assert entered == ["stage3", "stage4"]


def test_running_cook_keeps_its_own_recipe_copy():
    engine = started(recipe=ROAST)
    data = engine.to_dict()
    assert data["recipe"]["id"] == "roast_beef"
    restored = Engine.from_dict(data)
    assert restored.recipe == ROAST


def test_restore_rejects_unknown_version_and_missing_recipe():
    with pytest.raises(CookError):
        Engine.from_dict({"version": 99})
    data = started().to_dict()
    data["recipe"] = None
    with pytest.raises(CookError):
        Engine.from_dict(data)


# ----- snapshot -------------------------------------------------------------


def test_snapshot_values():
    engine = started()
    run_to(engine, 30, 40.0)
    snap = engine.snapshot(m(30))
    assert snap.phase == "render"
    assert snap.phase_name == "Trinn 1: 170 °C"
    assert snap.recipe_id == "nrk_langtidsstekt_ribbe"
    assert snap.next_phase == "slow"
    assert snap.next_phase_at == m(60)
    assert snap.oven == SetOven(170.0, OvenMode.CONVENTIONAL)
    assert snap.core == 40.0
    assert snap.status == Status.COOKING
    # Halfway between 10 °C at the start and 70 °C at the checkpoint.
    assert snap.expected_core == pytest.approx(40.0)
    assert [e.phase for e in snap.timeline] == [
        "render",
        "slow",
        "stage3",
        "stage4",
        "stage5",
        "grill",
        "rest",
    ]
    assert snap.timeline[0].status == "current"


def test_expected_curve_uses_the_measured_checkpoint():
    engine = started()
    run_to(engine, 60, 80.0)
    curve = engine.expected_curve(m(60))
    assert curve[0] == (T0, 10.0)
    assert curve[1] == (m(60), 80.0)
    assert curve[2][1] == 85.0
