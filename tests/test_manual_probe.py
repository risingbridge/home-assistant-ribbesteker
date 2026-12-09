"""A manual probe: the core readings are entered by hand (PLAN.md §4)."""

from datetime import timedelta

from custom_components.ribbesteker.core.engine import Alert, EventKind, Status
from custom_components.ribbesteker.core.recipe import Settings

from test_engine import ROAST, T0, alerts, events, m, started

MANUAL = Settings(probe_manual=True)


def needed(outputs):
    return [e.phase for e in events(outputs, EventKind.READING_NEEDED)]


def test_no_stale_alert_between_hand_readings():
    engine = started(MANUAL)
    out = engine.tick(m(40))
    assert Alert.PROBE_STALE not in engine.snapshot(m(40)).alerts
    assert alerts(out) == []
    # Without a reading for longer than it stays fresh, there is no current core.
    assert engine.snapshot(m(40)).core is None
    assert engine.snapshot(m(40)).status == Status.COOKING


def test_without_manual_the_same_gap_is_a_problem():
    engine = started()
    engine.tick(m(40))
    assert engine.snapshot(m(40)).alerts == {Alert.PROBE_STALE}


def test_a_hand_reading_counts_for_half_an_hour():
    engine = started(MANUAL)
    engine.update_probe(m(20), 45.0)
    assert engine.snapshot(m(49)).core == 45.0
    assert engine.snapshot(m(51)).core is None


def test_reading_asked_for_before_the_checkpoint_and_used():
    engine = started(MANUAL)
    assert engine.next_wakeup(m(1)) == m(50)  # stage 1 ends at 60, asked 10 min before
    out = engine.tick(m(50))
    assert needed(out) == ["render"]
    assert events(out, EventKind.READING_NEEDED)[0].data["at"] == m(60)
    snap = engine.snapshot(m(50))
    assert snap.reading_needed
    assert snap.status == Status.ATTENTION
    assert engine.tick(m(51)) == []  # asked once

    engine.update_probe(m(55), 50.0)
    assert not engine.snapshot(m(55)).reading_needed
    assert engine.snapshot(m(55)).status == Status.COOKING
    out = engine.tick(m(60))
    assert engine.state.phase == "slow"
    assert engine.state.checkpoint_core == 50.0  # the hand reading set stage 2's length
    assert Alert.CHECKPOINT_NO_PROBE not in alerts(out)


def test_a_recent_reading_needs_no_request():
    engine = started(MANUAL)
    engine.update_probe(m(45), 70.0)
    out = engine.tick(m(50))
    assert needed(out) == []
    assert not engine.snapshot(m(50)).reading_needed


def test_no_reading_at_the_checkpoint_falls_back_to_the_estimate():
    engine = started(MANUAL)
    engine.tick(m(50))
    out = engine.tick(m(60))
    assert Alert.CHECKPOINT_NO_PROBE in alerts(out)
    assert not engine.snapshot(m(60)).reading_needed  # the request ends with its phase


def test_reading_asked_for_before_the_exit_guard_and_again_after_an_extension():
    engine = started(MANUAL)
    engine.update_probe(m(55), 70.0)
    engine.tick(m(60))
    assert engine.state.phase == "slow"
    end = engine.state.phase_ends_at
    out = engine.tick(end - timedelta(minutes=10))
    assert needed(out) == ["slow"]
    engine.update_probe(end - timedelta(minutes=8), 80.0)  # below the guard's 83
    out = engine.tick(end)
    assert engine.state.phase == "slow"
    assert events(out, EventKind.PHASE_EXTENDED)
    new_end = engine.state.phase_ends_at
    assert new_end == end + timedelta(minutes=15)
    # The new end reads the core again, so it asks again.
    out = engine.tick(new_end - timedelta(minutes=10))
    assert needed(out) == ["slow"]


def test_phases_that_do_not_read_the_core_ask_nothing():
    engine = started(MANUAL)
    for _ in range(3):  # render, slow, stage3
        engine.skip(T0)
    assert engine.state.phase == "stage4"  # has an exit warning
    engine.skip(T0)
    assert engine.state.phase == "stage5"
    assert engine.next_wakeup(T0) == engine.state.phase_ends_at
    assert needed(engine.tick(engine.state.phase_ends_at - timedelta(minutes=10))) == []


def test_a_quick_second_entry_corrects_the_first():
    engine = started(MANUAL)
    engine.update_probe(m(30), 75.0)  # meant 57
    out = engine.update_probe(m(31), 57.0)
    assert alerts(out) == []  # no "probe moved"
    assert engine.snapshot(m(31)).core == 57.0
    assert len([r for r in engine.tracker.to_dict()["readings"]]) == 2  # start and 57


def test_one_hand_reading_at_target_ends_a_core_phase():
    engine = started(MANUAL, core=5.0, recipe=ROAST)
    engine.confirm(T0)
    assert engine.state.phase == "roast"
    engine.update_probe(m(40), 50.0)
    engine.update_probe(m(70), 57.0)
    assert engine.state.phase == "rest"


def test_manual_state_survives_a_restore():
    engine = started(MANUAL)
    engine.tick(m(50))
    restored = type(engine).from_dict(engine.to_dict(), MANUAL)
    assert restored.snapshot(m(51)).reading_needed
    assert restored.tick(m(52)) == []
