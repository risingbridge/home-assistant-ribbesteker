"""The golden test for milestone 2.

``golden/m1_simulations.json`` was recorded from the M1 engine, which had the NRK
ribbe written into code (commit 5941fe7). The generic engine, running the built-in
JSON recipe, must reproduce every phase time, oven command and event.

What changed on purpose, and is mapped back before comparing:
- Two alerts got generic names: ``grill_timeout`` → ``deadline_passed`` and
  ``core_low_before_high_heat`` → ``core_low_at_exit``.
- The checkpoint event data is generic: ``{"core", "sets_duration_of", "minutes"}``
  instead of ``{"core", "slow_minutes"}``.
- Events no longer carry an action id; the golden file does not record actions.
"""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from custom_components.ribbesteker.core.engine import Engine, Event, EventKind
from custom_components.ribbesteker.core.recipe import Settings
from custom_components.ribbesteker.core.simulator import SimUser, k_for_checkpoint, simulate

GOLDEN = json.loads((Path(__file__).parent / "golden" / "m1_simulations.json").read_text())

T0 = datetime(2026, 12, 24, 10, 0, tzinfo=timezone(timedelta(hours=1)))
OLD_ALERT_NAMES = {
    "deadline_passed": "grill_timeout",
    "core_low_at_exit": "core_low_before_high_heat",
}


def at(hours: float) -> datetime:
    return T0 + timedelta(hours=hours)


SCENARIOS = {
    "thin": lambda: simulate(T0, rib="thin", estimate="normal"),
    "normal": lambda: simulate(T0, rib="normal", estimate="normal"),
    "thick": lambda: simulate(T0, rib="thick", estimate="normal"),
    "scheduled": lambda: simulate(at(-1.5), start_time=T0),
    "very_thick": lambda: simulate(T0, food_k=k_for_checkpoint(42.0)),
    "dropout": lambda: simulate(T0, probe_dropouts=((at(2), at(2.5)),)),
    "no_grill_confirm": lambda: simulate(T0, user=SimUser(confirms_grill=False)),
    "wait_for_confirm": lambda: simulate(T0, engine=Engine(Settings(wait_for_confirm=True))),
}


def normalise(result):
    st = result.engine.state
    events = []
    for _, o in result.outputs:
        if not isinstance(o, Event):
            continue
        alert = o.alert.value if o.alert else None
        alert = OLD_ALERT_NAMES.get(alert, alert)
        data = dict(o.data) or None
        if o.kind == EventKind.CHECKPOINT:
            data = {"core": o.data["core"], "slow_minutes": o.data["minutes"]}
        events.append([o.at.isoformat(), o.kind.value, o.phase, alert, data])
    record = {
        "history": [[p, t.isoformat()] for p, t in st.history],
        "oven": [[t.isoformat(), o.temp, o.mode.value] for t, o in result.oven_commands],
        "events": events,
        "finished_at": result.finished_at.isoformat() if result.finished_at else None,
        "checkpoint_core": st.checkpoint_core,
        "slow_minutes": st.durations["slow"].total_seconds() / 60,
        "slow_extended_minutes": st.extensions.get("slow", timedelta(0)).total_seconds() / 60,
    }
    # Through JSON, so numbers compare the same way as the recorded file.
    return json.loads(json.dumps(record))


def test_golden_covers_every_scenario():
    assert set(SCENARIOS) == set(GOLDEN)


@pytest.mark.parametrize("name", sorted(GOLDEN))
def test_builtin_recipe_reproduces_m1(name):
    expected = GOLDEN[name]
    actual = normalise(SCENARIOS[name]())
    for key in ("history", "oven", "finished_at", "checkpoint_core", "slow_minutes", "slow_extended_minutes"):
        assert actual[key] == expected[key], key
    assert actual["events"] == expected["events"]
