#!/usr/bin/env python3
"""Simulate a full cook of a recipe and print the timeline.

Examples:
    .venv/bin/python scripts/simulate.py
    .venv/bin/python scripts/simulate.py --rib thick --estimate normal
    .venv/bin/python scripts/simulate.py --start 10:00 --now 08:30 --events
    .venv/bin/python scripts/simulate.py --recipe my_recipe.json --k 0.01
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from custom_components.ribbesteker.core.engine import Event, SetOven  # noqa: E402
from custom_components.ribbesteker.core.recipe_schema import RecipeError, load_recipe_file  # noqa: E402
from custom_components.ribbesteker.core.builtin import nrk_ribbe  # noqa: E402
from custom_components.ribbesteker.core.simulator import RIB_K, SimUser, simulate  # noqa: E402

DAY = datetime(2026, 12, 24, tzinfo=timezone(timedelta(hours=1)))


def at_clock(value: str) -> datetime:
    hours, minutes = value.split(":")
    return DAY.replace(hour=int(hours), minute=int(minutes))


def fmt(t) -> str:
    return t.strftime("%H:%M") if t else "  –  "


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--recipe", type=Path, help="recipe JSON file (default: the built-in NRK ribbe)")
    parser.add_argument("--rib", choices=sorted(RIB_K), default="normal", help="the simulated rib (ribbe only)")
    parser.add_argument("--k", type=float, help="heating constant per minute, instead of --rib")
    parser.add_argument("--start-core", type=float, default=10.0, help="core temperature at the start")
    parser.add_argument("--estimate", help="the user's estimate id (default: the recipe's default)")
    parser.add_argument("--now", default="10:00", help="clock time the simulation begins (HH:MM)")
    parser.add_argument("--start", help="scheduled start time (HH:MM). Without it, the food goes in at --now")
    parser.add_argument("--events", action="store_true", help="print every event and oven command")
    args = parser.parse_args()

    try:
        recipe = load_recipe_file(args.recipe) if args.recipe else nrk_ribbe()
    except RecipeError as err:
        print("The recipe is not valid:")
        for issue in err.issues:
            print(f"  {issue}")
        return 1

    has = {p.id for p in recipe.phases}
    result = simulate(
        at_clock(args.now),
        recipe=recipe,
        rib=args.rib,
        food_k=args.k,
        start_core=args.start_core,
        estimate=args.estimate,
        start_time=at_clock(args.start) if args.start else None,
        user=SimUser(
            grill_phase="grill" if "grill" in has else None,
            probe_moved_phase="slow" if "slow" in has else None,
        ),
    )
    state = result.engine.state

    print(f"Recipe: {recipe.name}   estimate: {state.estimate or '–'}")
    if state.checkpoint_core is not None:
        print(f"Checkpoint core: {state.checkpoint_core:.1f} °C")
    for phase, duration in state.durations.items():
        extra = state.extensions.get(phase)
        print(f"{phase}: {duration}" + (f" (+{extra} extension)" if extra else ""))
    print()
    print(f"{'Phase':<12} {'Start':>5}  {'Core at start':>13}")
    for phase, start in state.history:
        point = min(result.trace, key=lambda p: abs(p.at - start)) if result.trace else None
        core = f"{point.core:>10.1f} °C" if point else ""
        print(f"{phase:<12} {fmt(start):>5}  {core}")
    print()
    print(f"Finished: {fmt(result.finished_at)}")
    max_set = max((o.temp or 0 for _, o in result.oven_commands), default=0)
    print(f"Highest oven setpoint sent: {max_set:.0f} °C")

    if args.events:
        print()
        for t, o in result.outputs:
            if isinstance(o, SetOven):
                print(f"{fmt(t)}  OVEN   {o.mode.value} {o.temp if o.temp is not None else ''}")
            elif isinstance(o, Event):
                detail = o.alert.value if o.alert else (o.action or "")
                data = f" {o.data}" if o.data else ""
                print(f"{fmt(t)}  {o.kind.value:<17} {o.phase:<10} {detail}{data}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
