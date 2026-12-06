import math
from datetime import datetime, timedelta, timezone

import pytest

from custom_components.ribbesteker.core.predictor import ProbeEvent, ProbeTracker
from custom_components.ribbesteker.core.recipe import Settings

T0 = datetime(2026, 12, 24, 10, 0, tzinfo=timezone(timedelta(hours=1)))


def m(minutes: float) -> datetime:
    return T0 + timedelta(minutes=minutes)


def tracker_with(points, settings=None):
    tracker = ProbeTracker(settings or Settings())
    for minute, temp in points:
        tracker.add(m(minute), temp)
    return tracker


def test_rate_from_linear_readings():
    # 0.5 °C per minute = 30 °C per hour.
    tracker = tracker_with([(i, 50 + 0.5 * i) for i in range(0, 21)])
    assert tracker.rate_per_hour(m(20)) == pytest.approx(30.0)


def test_rate_needs_enough_data():
    tracker = tracker_with([(0, 50), (1, 51)])
    assert tracker.rate_per_hour(m(1)) is None


def test_stale_and_latest():
    tracker = tracker_with([(0, 60)])
    assert tracker.latest(m(4)) == 60
    assert not tracker.is_stale(m(5))
    assert tracker.is_stale(m(5.1))
    assert tracker.latest(m(6)) is None


def test_unavailable_reading_is_ignored():
    tracker = tracker_with([(0, 60)])
    assert tracker.add(m(1), None) == []
    assert tracker.add(m(2), float("nan")) == []
    assert tracker.last_reading.temp == 60


def test_probe_moved_resets_rate():
    tracker = tracker_with([(i, 60 + 0.5 * i) for i in range(0, 11)])
    events = tracker.add(m(11), 50.0)  # drop of 15 °C
    assert events == [ProbeEvent.MOVED]
    # Not enough readings since the move.
    assert tracker.rate_per_hour(m(11)) is None
    for i in range(12, 20):
        tracker.add(m(i), 50 + (i - 11) * 0.5)
    assert tracker.rate_per_hour(m(19)) == pytest.approx(30.0)


def test_value_at_picks_closest_fresh_reading():
    tracker = tracker_with([(0, 60), (10, 70), (20, 80)])
    assert tracker.value_at(m(9)) == 70
    assert tracker.value_at(m(21)) == 80
    assert tracker.value_at(m(40)) is None


def test_eta_first_order_model_is_exact_for_first_order_data():
    k = 0.01  # per minute
    oven = 90.0

    def core(t):
        return oven - (oven - 70) * math.exp(-k * t)

    tracker = tracker_with([(i, core(i)) for i in range(0, 21)])
    eta = tracker.eta(m(20), 85.0, oven)
    expected_minutes = -math.log((oven - 85) / (oven - 70)) / k
    # The rate is a straight-line fit, so allow a little error.
    assert abs((eta - m(expected_minutes)).total_seconds()) < 60


def test_eta_none_when_target_above_oven():
    tracker = tracker_with([(i, 70 + 0.2 * i) for i in range(0, 21)])
    assert tracker.eta(m(20), 95.0, 90.0) is None


def test_eta_now_when_already_there():
    tracker = tracker_with([(i, 86 + 0.01 * i) for i in range(0, 21)])
    assert tracker.eta(m(20), 85.0, 90.0) == m(20)


def test_roundtrip():
    tracker = tracker_with([(i, 60 + i) for i in range(10)])
    copy = ProbeTracker.from_dict(tracker.to_dict(), Settings())
    assert copy.rate_per_hour(m(9)) == tracker.rate_per_hour(m(9))
    assert copy.last_reading == tracker.last_reading


# ----- fast and slow probes -------------------------------------------------------


def s(seconds: float) -> datetime:
    return T0 + timedelta(seconds=seconds)


def test_realtime_gradual_pull_is_detected_once():
    tracker = ProbeTracker(Settings())
    events = []
    for i in range(120):  # steady at 70 °C, one reading a second
        events += tracker.add(s(i), 70.0)
    for i in range(120, 160):  # pulled out: cools 0.3 °C a second
        events += tracker.add(s(i), 70.0 - 0.3 * (i - 119))
    assert events == [ProbeEvent.MOVED]


def test_realtime_noise_is_not_a_moved_probe():
    import random

    rng = random.Random(3)
    tracker = ProbeTracker(Settings())
    events = []
    for i in range(3600):
        events += tracker.add(s(i), 70.0 + rng.gauss(0, 0.5))
    assert events == []


def test_realtime_readings_are_stored_in_ten_second_buckets():
    tracker = ProbeTracker(Settings())
    for i in range(90 * 60):  # 90 min, one reading a second
        tracker.add(s(i), 20.0 + i / 100)
    stored = tracker.to_dict()["readings"]
    assert len(stored) == 540
    # The newest reading is always available exactly.
    assert tracker.last_reading.at == s(90 * 60 - 1)
    assert tracker.latest(s(90 * 60)) == pytest.approx(20.0 + (90 * 60 - 1) / 100)
    # And the rate is still right: 0.01 °C a second = 36 °C an hour.
    assert tracker.rate_per_hour(s(90 * 60)) == pytest.approx(36.0, rel=0.01)


def test_dip_inside_a_bucket_breaks_a_hold():
    tracker = ProbeTracker(Settings())
    for i in range(0, 120):
        temp = 55.0 if i == 35 else 57.0  # one low reading, inside a 10 s bucket
        tracker.add(s(i), temp)
    held = tracker.held_at_or_above(56.0, s(0), s(119), timedelta(minutes=1))
    # Without the dip the run would complete at 60 s. It restarts after the dip's
    # bucket (30–39 s), so it completes a minute after that.
    assert held is not None and s(35 + 60) <= held <= s(119)


@pytest.mark.parametrize("interval", [1, 30])
def test_hold_works_for_fast_and_slow_probes(interval):
    tracker = ProbeTracker(Settings())
    for i in range(0, 300, interval):
        tracker.add(s(i), 57.0)
    held = tracker.held_at_or_above(56.0, s(0), s(299), timedelta(minutes=1))
    assert held is not None and s(60) <= held <= s(70)


def test_restore_of_old_two_value_readings():
    data = {"readings": [[T0.isoformat(), 60.0]], "rate_since": None}
    tracker = ProbeTracker.from_dict(data, Settings())
    assert tracker.last_reading.low == tracker.last_reading.high == 60.0
