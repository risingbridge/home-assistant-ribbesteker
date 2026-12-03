#!/usr/bin/env python3
"""Simulate a full ribbe cook and print the timeline.

Examples:
    .venv/bin/python scripts/simulate.py
    .venv/bin/python scripts/simulate.py --rib thick --guess normal
    .venv/bin/python scripts/simulate.py --start 10:00 --now 08:30
    .venv/bin/python scripts/simulate.py --rib normal --events
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from custom_components.ribbesteker.core.engine import Event, SetOven  # noqa: E402
from custom_components.ribbesteker.core.recipe import Thickness  # noqa: E402
from custom_components.ribbesteker.core.simulator import simulate  # noqa: E402

DAY = datetime(2026, 12, 24, tzinfo=timezone(timedelta(hours=1)))


def at_clock(value: str) -> datetime:
    hours, minutes = value.split(":")
    return DAY.replace(hour=int(hours), minute=int(minutes))


def fmt(t) -> str:
    return t.strftime("%H:%M") if t else "  –  "


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rib", choices=[t.value for t in Thickness], default="normal", help="the simulated rib")
    parser.add_argument("--guess", choices=[t.value for t in Thickness], help="the user's thickness guess (default: same as --rib)")
    parser.add_argument("--now", default="10:00", help="clock time the simulation begins (HH:MM)")
    parser.add_argument("--start", help="scheduled start time (HH:MM). Without it, the rib goes in at --now")
    parser.add_argument("--events", action="store_true", help="print every event and oven command")
    args = parser.parse_args()

    rib = Thickness(args.rib)
    result = simulate(
        at_clock(args.now),
        thickness=rib,
        guess=Thickness(args.guess) if args.guess else rib,
        start_time=at_clock(args.start) if args.start else None,
    )
    state = result.engine.state

    print(f"Rib: {rib.value}   checkpoint core: "
          f"{state.checkpoint_core:.1f} °C" if state.checkpoint_core is not None else "n/a", end="")
    print(f"   90 °C stage: {state.slow_duration} (+{state.slow_extended_by} extension)")
    print()
    print(f"{'Phase':<10} {'Start':>5}  {'Core at start':>13}")
    core_at = {p.at: p.core for p in result.trace}
    for phase, start in state.history:
        core = core_at.get(min(core_at, key=lambda t: abs(t - start))) if core_at else None
        print(f"{phase.value:<10} {fmt(start):>5}  {core:>10.1f} °C" if core is not None else f"{phase.value:<10} {fmt(start):>5}")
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
                detail = o.action.value if o.action else (o.alert.value if o.alert else "")
                data = f" {o.data}" if o.data else ""
                print(f"{fmt(t)}  {o.kind.value:<17} {o.phase.value:<9} {detail}{data}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
