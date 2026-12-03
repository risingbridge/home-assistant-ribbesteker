"""A simple oven and rib model, and a runner that drives the engine against it.

Used by the tests, by ``scripts/simulate.py``, and later by the dry-run mode.

Rib model: first order, dT/dt = k·(T_oven − T), with k calibrated per thickness
so that a rib tempered to 10 °C reaches the recipe's checkpoint temperature
after 60 min in a preheated 170 °C oven (80, 70 and 50 °C). Real ribs stall
from evaporation, so this model runs a bit hot in the later stages. It is good
enough to exercise the engine, not to predict a real cook.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Optional, Tuple

from .engine import Engine, Event, EventKind, Output, SetOven
from .recipe import Action, OvenMode, PhaseId, Thickness


def k_for_checkpoint(core_after_hour: float, start_core: float = 10.0, oven: float = 170.0) -> float:
    """k (per minute) that brings the core to ``core_after_hour`` in 60 min."""
    return -math.log((oven - core_after_hour) / (oven - start_core)) / 60.0


RIB_K = {
    Thickness.THIN: k_for_checkpoint(80.0),
    Thickness.NORMAL: k_for_checkpoint(70.0),
    Thickness.THICK: k_for_checkpoint(50.0),
}

ROOM_TEMP = 20.0
GRILL_TEMP = 260.0


@dataclass
class OvenModel:
    temp: float = ROOM_TEMP
    target: Optional[float] = None
    mode: OvenMode = OvenMode.OFF
    grill: bool = False
    heat_rate: float = 8.0  # °C per minute
    cool_rate: float = 2.0  # °C per minute

    def apply(self, command: SetOven) -> None:
        self.mode = command.mode
        self.target = command.temp
        if command.mode == OvenMode.OFF:
            self.grill = False

    def step(self, minutes: float) -> None:
        goal = ROOM_TEMP
        if self.grill:
            goal = GRILL_TEMP
        elif self.mode != OvenMode.OFF and self.target is not None:
            goal = self.target
        if self.temp < goal:
            self.temp = min(goal, self.temp + self.heat_rate * minutes)
        else:
            self.temp = max(goal, self.temp - self.cool_rate * minutes)


@dataclass
class RibModel:
    k: float
    core: float = 10.0

    def step(self, oven_temp: float, minutes: float) -> None:
        self.core += self.k * (oven_temp - self.core) * minutes
        self.core = min(self.core, 99.0)


@dataclass
class SimUser:
    """How the simulated person behaves."""

    confirm_delay: timedelta = timedelta(minutes=2)
    grill_time: timedelta = timedelta(minutes=5)  # grill on until the crackling is done
    confirms_grill: bool = True
    # When flipping the rib, the probe reads low for a while after it goes back in.
    flip_probe_dip: float = 15.0
    flip_dip_recovery: timedelta = timedelta(minutes=3)


@dataclass
class TracePoint:
    at: datetime
    phase: PhaseId
    oven_target: Optional[float]
    oven_mode: OvenMode
    oven_temp: float
    core: float
    probe: Optional[float]


@dataclass
class SimResult:
    engine: Engine
    trace: List[TracePoint] = field(default_factory=list)
    outputs: List[Tuple[datetime, Output]] = field(default_factory=list)
    finished_at: Optional[datetime] = None

    @property
    def events(self) -> List[Event]:
        return [o for _, o in self.outputs if isinstance(o, Event)]

    @property
    def oven_commands(self) -> List[Tuple[datetime, SetOven]]:
        return [(t, o) for t, o in self.outputs if isinstance(o, SetOven)]

    def phase_starts(self) -> List[Tuple[PhaseId, datetime]]:
        return list(self.engine.state.history)


def simulate(
    begin: datetime,
    *,
    thickness: Thickness = Thickness.NORMAL,
    rib_k: Optional[float] = None,
    start_time: Optional[datetime] = None,
    guess: Optional[Thickness] = None,
    engine: Optional[Engine] = None,
    user: Optional[SimUser] = None,
    step: timedelta = timedelta(seconds=30),
    probe_interval: timedelta = timedelta(seconds=60),
    probe_noise: float = 0.2,
    probe_dropouts: Tuple[Tuple[datetime, datetime], ...] = (),
    max_duration: timedelta = timedelta(hours=16),
    seed: int = 1,
) -> SimResult:
    """Run a full cook from ``begin``.

    Without ``start_time`` the rib goes in at ``begin`` (oven already preheated).
    With ``start_time`` the oven starts cold and the user puts the rib in when
    the engine asks, at the start time.
    """
    engine = engine or Engine()
    user = user or SimUser()
    rng = random.Random(seed)
    rib = RibModel(k=rib_k if rib_k is not None else RIB_K[thickness], core=10.0)
    oven = OvenModel()
    if start_time is None:
        oven.apply(SetOven(170.0, OvenMode.CONVENTIONAL))
        oven.temp = 170.0
    result = SimResult(engine)

    def handle(t: datetime, outputs: List[Output]) -> None:
        for o in outputs:
            result.outputs.append((t, o))
            if isinstance(o, SetOven):
                oven.apply(o)
            elif isinstance(o, Event) and o.kind == EventKind.FINISHED:
                result.finished_at = t

    rib_in = start_time is None
    probe_dip_until: Optional[datetime] = None
    grill_on_at: Optional[datetime] = None
    next_probe = begin
    t = begin

    # The probe is read once before the start, as the HA layer would do.
    handle(t, engine.update_probe(t, rib.core))
    handle(t, engine.start(t, start_time=start_time, thickness=guess or thickness))

    end = begin + max_duration
    minutes = step.total_seconds() / 60.0
    while t < end and engine.is_active:
        t += step
        oven.step(minutes)
        if rib_in:
            rib.step(oven.temp, minutes)

        # Probe reading.
        if t >= next_probe:
            next_probe = t + probe_interval
            dropped = any(a <= t < b for a, b in probe_dropouts)
            reading: Optional[float] = None
            if not dropped:
                reading = rib.core + rng.gauss(0.0, probe_noise)
                if probe_dip_until is not None and t < probe_dip_until:
                    left = (probe_dip_until - t) / user.flip_dip_recovery
                    reading -= user.flip_probe_dip * left
            handle(t, engine.update_probe(t, reading))
        else:
            handle(t, engine.tick(t))

        result.trace.append(
            TracePoint(
                t,
                engine.state.phase,
                oven.target,
                oven.mode,
                oven.temp,
                rib.core,
                engine.tracker.latest(t),
            )
        )

        # The user.
        st = engine.state
        action = st.pending_action
        if action is None or st.action_since is None:
            continue
        waited = t - st.action_since
        if action == Action.SCALD_AND_PUT_IN:
            if start_time is not None and t >= max(start_time, st.action_since + user.confirm_delay):
                rib_in = True
                handle(t, engine.confirm(t))
        elif action == Action.TURN_ON_GRILL:
            if grill_on_at is None and waited >= user.confirm_delay:
                oven.grill = True
                grill_on_at = t
            if (
                user.confirms_grill
                and grill_on_at is not None
                and t - grill_on_at >= user.grill_time
            ):
                handle(t, engine.confirm(t))
        elif action == Action.FLIP_AND_BRIDGE and waited >= user.confirm_delay:
            probe_dip_until = t + user.flip_dip_recovery
            handle(t, engine.confirm(t))
        elif action in (Action.ADD_VEGETABLES, Action.TAKE_OUT_AND_REST) and waited >= user.confirm_delay:
            handle(t, engine.confirm(t))

    return result
