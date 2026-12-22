"""Several probes combined into one core temperature (core/probes.py)."""

from datetime import datetime, timedelta, timezone

import pytest

from custom_components.ribbesteker.core.probes import ProbeGroup, ProbeStatus
from custom_components.ribbesteker.core.recipe import Settings

T0 = datetime(2026, 12, 24, 10, 0, tzinfo=timezone.utc)


def m(minutes: float) -> datetime:
    return T0 + timedelta(minutes=minutes)


class Cook:
    """Feeds probes a, b, ... once every ``step`` minutes. None: the probe is silent."""

    def __init__(self, ids="ab", in_food=True):
        self.group = ProbeGroup(Settings(), ids)
        self.ids, self.in_food, self.t, self.core = ids, in_food, 0.0, None

    def feed(self, *temps, step=1.0):
        for probe, temp in zip(self.ids, temps):
            if temp is not None:
                core = self.group.add(m(self.t), probe, temp, self.in_food)
                self.core = core if core is not None else self.core
        self.t += step
        return self.core

    def status(self, probe):
        return self.group.status(m(self.t), probe)


def test_the_core_is_the_coldest_probe_not_the_average():
    cook = Cook("abc")
    assert cook.feed(62.0, 55.0, 70.0) == 55.0
    assert cook.group.coldest(m(0)) == "b"


def test_a_probe_out_in_the_hot_oven_does_not_matter():
    cook = Cook()
    cook.feed(50.0, 52.0)
    assert cook.feed(50.0, 160.0) == 50.0
    assert cook.status("b") == ProbeStatus.IMPLAUSIBLE
    assert cook.feed(50.0, 88.0) == 50.0


def test_a_broken_sensor_reading_very_low_is_set_aside():
    cook = Cook()
    cook.feed(50.0, 52.0)
    assert cook.feed(50.0, -127.0) == 50.0
    assert cook.status("b") == ProbeStatus.IMPLAUSIBLE


def test_losing_the_coldest_probe_does_not_make_the_core_jump():
    cook = Cook()
    cook.feed(50.0, 60.0)
    for _ in range(8):  # a is silent past the stale limit
        cook.feed(None, 60.0)
    assert cook.status("a") == ProbeStatus.NO_READING
    assert cook.core == 50.0
    # The distance shrinks as the meat converges: half as far from 100, half the gap.
    assert cook.feed(None, 80.0) == pytest.approx(75.0)
    # Back again: its own reading counts.
    assert cook.feed(72.0, 80.0) == 72.0


def test_losing_a_warmer_probe_changes_nothing():
    cook = Cook()
    cook.feed(50.0, 60.0)
    for _ in range(8):
        cook.feed(50.0, None)
    assert cook.core == 50.0


def test_losing_the_coldest_probes_one_after_the_other():
    cook = Cook("abc")
    cook.feed(50.0, 55.0, 60.0)
    for _ in range(8):
        cook.feed(None, 55.0, 60.0)
    assert cook.core == 50.0
    for _ in range(8):
        cook.feed(None, None, 60.0)
    assert cook.core == 50.0


def test_a_pulled_probe_is_set_aside_until_it_is_back():
    cook = Cook()
    cook.feed(60.0, 64.0, step=0.2)
    for t in (57.0, 54.0, 50.0, 40.0, 25.0):  # pulled out of the meat, cooling
        cook.feed(t, 64.0, step=0.2)
    assert cook.status("a") == ProbeStatus.MOVED
    assert cook.core == pytest.approx(60.0)  # not 25, and not up to 64 either
    cook.feed(58.0, 64.0)
    assert cook.status("a") == ProbeStatus.OK
    assert cook.core == 58.0


def test_a_pulled_probe_that_passes_the_others_on_the_way_down_stays_out():
    cook = Cook()
    cook.feed(60.0, 80.0)
    for t in (70.0, 61.0, 52.0, 43.0):
        cook.feed(60.0, t, step=0.2)
    assert cook.status("b") == ProbeStatus.MOVED
    assert cook.core == 60.0


def test_all_probes_pulled_the_last_one_is_kept_for_the_engine_to_warn_about():
    cook = Cook()
    cook.feed(60.0, 60.0)
    for t in (50.0, 40.0):
        cook.feed(t, t, step=0.2)
    assert cook.status("a") == ProbeStatus.MOVED
    assert cook.status("b") == ProbeStatus.OK
    assert cook.core == 40.0


def test_a_probe_left_on_the_counter_is_found_out():
    cook = Cook()
    for i in range(40):
        cook.feed(22.0, 10.0 + i)
    assert cook.status("a") == ProbeStatus.NOT_RISING
    assert cook.core == 49.0  # no gap kept for a probe that was never in the meat
    # Put in after all: it starts to rise.
    for i in range(3):
        cook.feed(24.0 + i, 50.0 + i)
    assert cook.status("a") == ProbeStatus.OK
    assert cook.core == 26.0


def test_a_slow_core_is_not_mistaken_for_a_probe_outside():
    cook = Cook()
    for i in range(60):
        cook.feed(8.0 + 0.1 * i, 10.0 + i)
        assert cook.status("a") == ProbeStatus.OK


def test_nothing_is_judged_before_the_food_is_in():
    cook = Cook(in_food=False)
    cook.feed(22.0, 22.0)
    cook.feed(6.0, 22.0, step=0.2)  # into the cold meat
    assert cook.status("a") == ProbeStatus.OK
    assert cook.core == 6.0


def test_no_core_when_no_probe_can_be_used_but_an_implausible_one_is_passed_on():
    cook = Cook()
    cook.feed(50.0, 52.0)
    assert cook.group.add(m(1), "a", None, True) is None
    late = m(30)
    assert cook.group.add(late, "a", 130.0, True) == 130.0


def test_a_silent_probe_coming_and_going_keeps_the_hold_through_a_restore():
    cook = Cook()
    cook.feed(50.0, 60.0)
    for _ in range(8):
        cook.feed(None, 60.0)
    again = ProbeGroup(Settings(), "ab")
    again.restore(cook.group.to_dict())
    assert again.add(m(cook.t), "b", 60.0, True) == 50.0
    # A probe that was removed from the setup takes its gap with it.
    alone = ProbeGroup(Settings(), "bc")
    alone.restore(cook.group.to_dict())
    assert alone.add(m(cook.t), "b", 60.0, True) == 60.0


def test_a_frozen_probe_ignored_by_the_user_leaves_no_gap():
    cook = Cook()
    for i in range(10):  # a is unplugged, but its last value keeps coming
        cook.feed(40.0, 41.0 + i)
    assert cook.status("a") == ProbeStatus.OK
    assert cook.core == 40.0
    assert cook.group.set_ignored(m(cook.t), "a", True) == 50.0
    assert cook.status("a") == ProbeStatus.IGNORED
    assert cook.group.coldest(m(cook.t)) == "b"
    assert cook.feed(40.0, 51.0) == 51.0


def test_ignoring_a_lost_probe_drops_the_gap_it_left():
    cook = Cook()
    cook.feed(40.0, 60.0)
    for _ in range(8):
        cook.feed(None, 60.0)
    assert cook.core == 40.0
    assert cook.group.set_ignored(m(cook.t), "a", True) == 60.0


def test_a_probe_trusted_again_is_judged_afresh():
    cook = Cook()
    for i in range(40):
        cook.feed(22.0, 10.0 + i)
    assert cook.status("a") == ProbeStatus.NOT_RISING
    cook.group.set_ignored(m(cook.t), "a", True)
    assert cook.group.set_ignored(m(cook.t), "a", False) == 22.0
    assert cook.status("a") == ProbeStatus.OK


def test_the_last_probe_cannot_be_ignored():
    cook = Cook()
    cook.feed(40.0, 60.0)
    cook.group.set_ignored(m(0), "a", True)
    with pytest.raises(ValueError):
        cook.group.set_ignored(m(0), "b", True)
    assert cook.status("b") == ProbeStatus.OK


def test_an_ignored_probe_never_stands_in_for_the_others():
    cook = Cook()
    cook.feed(40.0, 60.0)
    cook.group.set_ignored(m(cook.t), "a", True)
    for _ in range(8):
        cook.feed(40.0, None)
    assert cook.status("b") == ProbeStatus.NO_READING
    assert cook.group.add(m(cook.t), "a", 40.0, True) is None


def test_ignored_probes_survive_a_restore():
    cook = Cook()
    cook.feed(40.0, 60.0)
    cook.group.set_ignored(m(cook.t), "a", True)
    again = ProbeGroup(Settings(), "ab")
    again.restore(cook.group.to_dict())
    assert again.ignored == {"a"}
    # With b removed from the setup, nothing else is left: a counts again.
    alone = ProbeGroup(Settings(), "a")
    alone.restore(cook.group.to_dict())
    assert alone.ignored == set()
